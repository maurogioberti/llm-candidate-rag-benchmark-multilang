using YamlDotNet.Serialization;

namespace Rag.Candidates.Core.Domain.Configuration;

public class OllamaSettings
{
    [YamlMember(Alias = "base_url")]
    public required string BaseUrl { get; set; }

    [YamlMember(Alias = "num_ctx")]
    public int NumCtx { get; set; } = DefaultNumCtx;

    public const int DefaultNumCtx = 8192;
}
