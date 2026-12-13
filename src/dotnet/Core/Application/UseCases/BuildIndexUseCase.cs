using Rag.Candidates.Core.Application.DTOs;
using Rag.Candidates.Core.Application.Interfaces;
using Rag.Candidates.Core.Application.Services;
using Rag.Candidates.Core.Domain.Configuration;
using Rag.Candidates.Core.Domain.Entities;
using System.Text.Encodings.Web;
using System.Text.Json;

namespace Rag.Candidates.Core.Application.UseCases;

public sealed class BuildIndexUseCase
{
    private readonly IEmbeddingsClient _embeddingsClient;
    private readonly IVectorStore _vectorStore;
    private readonly IResourceLoader _resourceLoader;
    private readonly ILlmFineTuningService _fineTuningService;
    private readonly ICandidateFactory _candidateFactory;
    private readonly IInstructionPairsService _instructionPairsService;
    private readonly string _collection;
    private readonly VectorMetadataConfig _metadataConfig;
    private readonly VectorMetadataBuilder _metadataBuilder;
    private readonly SkillDocumentBuilder _skillDocumentBuilder;
    private readonly RecursiveTextSplitter _textSplitter = new(ChunkSize, ChunkOverlap);

    private const string LlmPrefix = "[LLMInstruction]";
    private const string RowIdKey = "_row_id";
    private const string UnknownValue = "unknown";
    private const string CandidateLoadErrorMessage = "Error loading candidate (schema validation failed): {0}";
    private const int ChunkSize = 600;
    private const int ChunkOverlap = 60;

    private static readonly JsonSerializerOptions InstructionJsonOptions = new()
    {
        Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping
    };

    private readonly string _provider;

    public BuildIndexUseCase(
        IEmbeddingsClient embeddingsClient,
        IVectorStore vectorStore,
        IResourceLoader resourceLoader,
        ILlmFineTuningService fineTuningService,
        ICandidateFactory candidateFactory,
        IInstructionPairsService instructionPairsService,
        VectorStorageSettings vectorSettings)
    {
        _embeddingsClient = embeddingsClient;
        _vectorStore = vectorStore;
        _resourceLoader = resourceLoader;
        _fineTuningService = fineTuningService;
        _candidateFactory = candidateFactory;
        _instructionPairsService = instructionPairsService;
        _collection = vectorSettings.CollectionName;
        _provider = vectorSettings.Type.ToUpperInvariant();
        
        _metadataConfig = VectorMetadataConfig.Default;
        _metadataBuilder = new VectorMetadataBuilder(_metadataConfig);
        _skillDocumentBuilder = new SkillDocumentBuilder(_metadataConfig);
    }

    public async Task<IndexInfo> ExecuteAsync(CancellationToken ct = default)
    {
        await _vectorStore.RecreateCollectionAsync(_collection, ct);

        var documents = new List<string>();
        var metadata = new List<Dictionary<string, object>>();
        var candidateCount = 0;

        // Load candidates
        var candidateRecords = await _resourceLoader.LoadCandidateRecordsAsync(ct);
        foreach (var candidateJson in candidateRecords)
        {
            Candidate candidate;
            try
            {
                var candidateRecord = _candidateFactory.FromJson(candidateJson);
                var candidateId = candidateRecord.GeneralInfo?.CandidateId ?? UnknownValue;

                candidate = _candidateFactory.CreateCandidate(candidateRecord, candidateId);
            }
            catch (Exception ex)
            {
                Console.WriteLine(string.Format(CandidateLoadErrorMessage, ex.Message));
                continue;
            }

            candidateCount++;

            var candidateMetadata = _metadataBuilder.BuildCandidateMetadata(
                candidate: candidate.CandidateRecord,
                candidateId: candidate.CandidateId,
                englishLevel: candidate.GeneralInfo?.EnglishLevel ?? UnknownValue,
                englishLevelNum: EnglishLevelToNum(candidate.GeneralInfo?.EnglishLevel)
            );

            foreach (var block in candidate.ToTextBlocks())
            {
                AddChunks(documents, metadata, block, candidateMetadata);
            }

            var skillDocuments = _skillDocumentBuilder.BuildSkillDocuments(
                candidate: candidate.CandidateRecord,
                candidateId: candidate.CandidateId,
                seniorityLevel: candidate.GeneralInfo?.SeniorityLevel?.ToString() ?? UnknownValue,
                yearsExperience: candidate.GeneralInfo?.YearsExperience ?? 0
            );

            foreach (var (content, skillMetadata) in skillDocuments)
            {
                AddChunks(documents, metadata, content, skillMetadata);
            }
        }

        // Load instruction pairs
        var instructionPairs = await _instructionPairsService.GetInstructionPairsAsync(ct: ct);
        foreach (var (text, pairMetadata) in instructionPairs)
        {
            AddChunks(documents, metadata, text, pairMetadata);
        }

        // Load LLM instructions
        var llmInstructions = await _resourceLoader.LoadLlmInstructionRecordsAsync(ct);
        foreach (var instruction in llmInstructions)
        {
            var content = $"{LlmPrefix} Instruction: {instruction.Instruction}\nInput:\n{ToJson(instruction.Input)}\nOutput:\n{ToJson(instruction.Output)}";
            AddChunks(documents, metadata, content, new Dictionary<string, object>
            {
                [_metadataConfig.FieldType] = _metadataConfig.TypeLlmInstruction,
                [RowIdKey] = instruction.RowId
            });
        }

        if (documents.Count == 0)
        {
            return new IndexInfo(0, 0, 0, _provider);
        }

        // Generate embeddings
        var embeddings = await _embeddingsClient.EmbedAsync(documents, ct);

        // Upsert to vector store
        var items = documents.Select((doc, index) => (
            Id: index.ToString(),
            Vector: embeddings[index],
            Document: doc,
            Metadata: metadata[index]
        ));

        await _vectorStore.UpsertAsync(_collection, items, ct);

        // Get total count
        var totalPoints = await _vectorStore.CountAsync(_collection, ct);

        return new IndexInfo(
            Candidates: candidateCount,
            Chunks: documents.Count,
            Points: totalPoints,
            Provider: _provider
        );
    }

    private static string ToJson(object value) => JsonSerializer.Serialize(value, InstructionJsonOptions);

    private void AddChunks(
        List<string> documents,
        List<Dictionary<string, object>> metadata,
        string text,
        Dictionary<string, object> chunkMetadata)
    {
        foreach (var chunk in _textSplitter.Split(text))
        {
            documents.Add(chunk);
            metadata.Add(chunkMetadata);
        }
    }

    private static int EnglishLevelToNum(string? level)
    {
        if (string.IsNullOrEmpty(level))
            return 0;

        return level.ToUpperInvariant() switch
        {
            "A1" => 1,
            "A2" => 2,
            "B1" => 3,
            "B2" => 4,
            "C1" => 5,
            "C2" => 6,
            "BASIC" => 2,
            "CONVERSATIONAL" => 3,
            "FLUENT" => 5,
            "NATIVE" => 6,
            "ADVANCED" => 5,
            _ => 0
        };
    }
}