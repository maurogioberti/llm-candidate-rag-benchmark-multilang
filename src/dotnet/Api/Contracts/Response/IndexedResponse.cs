namespace Rag.Candidates.Api.Contracts.Response;

internal sealed record IndexedResponse(IndexedData Indexed);
internal sealed record IndexedData(int Candidates, int Chunks, int Points, string Provider);