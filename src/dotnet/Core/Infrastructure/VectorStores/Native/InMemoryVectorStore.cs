using System.Collections.Concurrent;
using Microsoft.Extensions.VectorData;
using Rag.Candidates.Core.Application.Interfaces;
using ToolkitInMemoryVectorStore = CommunityToolkit.VectorData.InMemory.InMemoryVectorStore;

namespace Rag.Candidates.Core.Infrastructure.VectorStores.Native;

public sealed class InMemoryVectorStore : IVectorStore
{
    private readonly ToolkitInMemoryVectorStore _store = new();
    private readonly ConcurrentDictionary<string, VectorStoreCollection<string, VectorRecord>> _collections = new();
    private readonly ILogger<InMemoryVectorStore>? _logger;

    private const string CollectionNotFoundMsg = "Collection '{0}' not found";
    private const string SearchLogTemplate = "Searching in collection {Collection} with limit={Limit}, filter={Filter}";
    private const string SearchResultLogTemplate = "Search returned {ResultCount} results. Top scores: {TopScores}";
    private const string FilterNone = "none";
    private const string FilterSeparator = ", ";
    private const string TopScoreFormat = "F4";
    private const int TopScoresToShow = 3;

    public InMemoryVectorStore(ILogger<InMemoryVectorStore>? logger = null) => _logger = logger;

    public async Task EnsureCollectionAsync(string name, CancellationToken ct = default)
    {
        var collection = _collections.GetOrAdd(name, n => _store.GetCollection<string, VectorRecord>(n));
        await collection.EnsureCollectionExistsAsync(ct);
    }

    public async Task RecreateCollectionAsync(string name, CancellationToken ct = default)
    {
        if (_collections.TryRemove(name, out var existing))
        {
            await existing.EnsureCollectionDeletedAsync(ct);
        }

        await EnsureCollectionAsync(name, ct);
    }

    public async Task UpsertAsync(string collection, IEnumerable<(string Id, float[] Vector, string Document, Dictionary<string, object> Metadata)> items, CancellationToken ct = default)
    {
        if (!_collections.TryGetValue(collection, out var coll))
            throw new InvalidOperationException(string.Format(CollectionNotFoundMsg, collection));

        var records = items.Select(item => new VectorRecord
        {
            Id = item.Id,
            Document = item.Document,
            Metadata = item.Metadata,
            Vector = item.Vector
        });

        await coll.UpsertAsync(records, ct);
    }

    public async Task<(string Document, Dictionary<string, object> Metadata, float Score)[]> SearchAsync(
        string collection,
        float[] queryVector,
        int limit = 10,
        Dictionary<string, object>? filter = null,
        CancellationToken ct = default)
    {
        if (!_collections.TryGetValue(collection, out var coll))
            return Array.Empty<(string, Dictionary<string, object>, float)>();

        _logger?.LogInformation(SearchLogTemplate,
            collection, limit, filter != null ? string.Join(FilterSeparator, filter.Select(kv => $"{kv.Key}={kv.Value}")) : FilterNone);

        var options = new VectorSearchOptions<VectorRecord>();
        if (filter != null)
        {
            options.Filter = record => MetadataFilterEvaluator.Matches(record.Metadata, filter);
        }

        var results = new List<(string Document, Dictionary<string, object> Metadata, float Score)>(limit);
        await foreach (var hit in coll.SearchAsync(new ReadOnlyMemory<float>(queryVector), limit, options, ct))
        {
            results.Add((hit.Record.Document, hit.Record.Metadata, (float)(hit.Score ?? 0d)));
        }

        _logger?.LogInformation(SearchResultLogTemplate,
            results.Count,
            string.Join(FilterSeparator, results.Take(TopScoresToShow).Select(r => r.Score.ToString(TopScoreFormat))));

        return results.ToArray();
    }

    public async Task DeleteAsync(string collection, string id, CancellationToken ct = default)
    {
        if (_collections.TryGetValue(collection, out var coll))
        {
            await coll.DeleteAsync(id, ct);
        }
    }

    public async Task<int> CountAsync(string collection, CancellationToken ct = default)
    {
        if (!_collections.TryGetValue(collection, out var coll))
            return 0;

        var count = 0;
        await foreach (var _ in coll.GetAsync(record => true, int.MaxValue, cancellationToken: ct))
        {
            count++;
        }

        return count;
    }
}
