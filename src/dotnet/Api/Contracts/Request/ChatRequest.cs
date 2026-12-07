using System.Text.Json.Serialization;

namespace Rag.Candidates.Api.Contracts.Request;

internal sealed record ChatRequest(string Question, ChatFilters? Filters);

internal sealed record ChatFilters(
    bool? Prepared,
    [property: JsonPropertyName("english_min")] string? EnglishMin,
    [property: JsonPropertyName("candidate_ids")] string[]? CandidateIds);