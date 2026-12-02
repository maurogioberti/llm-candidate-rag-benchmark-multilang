using Microsoft.Extensions.VectorData;

namespace Rag.Candidates.Core.Infrastructure.VectorStores.Native;

public sealed class VectorRecord
{
    public const int EmbeddingDimensions = 384;

    [VectorStoreKey]
    public string Id { get; set; } = string.Empty;

    [VectorStoreData]
    public string Document { get; set; } = string.Empty;

    [VectorStoreData]
    public Dictionary<string, object> Metadata { get; set; } = new();

    [VectorStoreVector(EmbeddingDimensions, DistanceFunction = DistanceFunction.CosineSimilarity)]
    public ReadOnlyMemory<float> Vector { get; set; }
}
