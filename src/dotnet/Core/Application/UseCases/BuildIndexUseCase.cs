using Rag.Candidates.Core.Application.DTOs;
using Rag.Candidates.Core.Application.Interfaces;
using Rag.Candidates.Core.Application.Services;
using Rag.Candidates.Core.Domain.Configuration;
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
    private const string ProviderSemanticKernel = "Semantic Kernel";
    private const string PreparedKey = "prepared";
    private const string RowIdKey = "_row_id";
    private const string InstructionPairType = "instruction_pair";
    private const int ChunkSize = 600;
    private const int ChunkOverlap = 60;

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
        
        _metadataConfig = VectorMetadataConfig.Default;
        _metadataBuilder = new VectorMetadataBuilder(_metadataConfig);
        _skillDocumentBuilder = new SkillDocumentBuilder(_metadataConfig);
    }

    public async Task<IndexInfo> ExecuteAsync(CancellationToken ct = default)
    {
        await _vectorStore.EnsureCollectionAsync(_collection, ct);

        var documents = new List<string>();
        var metadata = new List<Dictionary<string, object>>();

        // Load candidates
        var candidateRecords = await _resourceLoader.LoadCandidateRecordsAsync(ct);
        foreach (var candidateJson in candidateRecords)
        {
            try
            {
                var tempCandidate = _candidateFactory.FromJson(candidateJson);
                var candidateId = tempCandidate.GeneralInfo?.CandidateId ?? "unknown";
                
                var candidate = _candidateFactory.FromJsonToCandidate(candidateJson, candidateId);
                var textBlocks = candidate.ToTextBlocks();

                var enrichedMetadata = _metadataBuilder.BuildCandidateMetadata(
                    candidate: candidate.CandidateRecord,
                    candidateId: candidate.CandidateId,
                    englishLevel: candidate.GeneralInfo?.EnglishLevel ?? "unknown",
                    englishLevelNum: EnglishLevelToNum(candidate.GeneralInfo?.EnglishLevel)
                );
                
                enrichedMetadata[PreparedKey] = candidate.Prepared;

                foreach (var block in textBlocks)
                {
                    AddChunks(documents, metadata, block, enrichedMetadata);
                }
                
                var skillDocuments = _skillDocumentBuilder.BuildSkillDocuments(
                    candidate: candidate.CandidateRecord,
                    candidateId: candidate.CandidateId,
                    seniorityLevel: candidate.GeneralInfo?.SeniorityLevel?.ToString() ?? "unknown",
                    yearsExperience: candidate.GeneralInfo?.YearsExperience ?? 0
                );
                
                foreach (var (content, skillMetadata) in skillDocuments)
                {
                    AddChunks(documents, metadata, content, skillMetadata);
                }
            }
            catch (Exception ex)
            {
                throw new InvalidOperationException($"Error processing candidate: {ex.Message}", ex);
            }
        }

        // Load LLM instructions
        var llmInstructions = await _resourceLoader.LoadLlmInstructionRecordsAsync(ct);
        foreach (var instruction in llmInstructions)
        {
            var content = $"{LlmPrefix} Instruction: {instruction.Instruction}\nInput:\n{JsonSerializer.Serialize(instruction.Input)}\nOutput:\n{JsonSerializer.Serialize(instruction.Output)}";
            AddChunks(documents, metadata, content, new Dictionary<string, object>
            {
                [_metadataConfig.FieldType] = _metadataConfig.TypeLlmInstruction,
                [RowIdKey] = instruction.RowId
            });
        }

        // Load instruction pairs
        var instructionPairs = await _instructionPairsService.GetInstructionPairsAsync(ct: ct);
        foreach (var (text, meta) in instructionPairs)
        {
            var instructionMetadata = new Dictionary<string, object>(meta)
            {
                [_metadataConfig.FieldType] = InstructionPairType
            };
            AddChunks(documents, metadata, text, instructionMetadata);
        }

        if (documents.Count == 0)
        {
            return new IndexInfo(0, 0, 0, ProviderSemanticKernel);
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
            Candidates: candidateRecords.Length,
            Chunks: documents.Count,
            Points: totalPoints,
            Provider: ProviderSemanticKernel
        );
    }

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