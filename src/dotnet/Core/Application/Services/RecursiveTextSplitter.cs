using System.Text;

namespace Rag.Candidates.Core.Application.Services;

/// <summary>
/// Splits text into overlapping chunks, trying paragraph, line and word boundaries before
/// falling back to single characters. Mirrors LangChain's RecursiveCharacterTextSplitter
/// with its default separators, so both stacks index the same chunks for the same text.
/// </summary>
public sealed class RecursiveTextSplitter
{
    private static readonly string[] Separators = ["\n\n", "\n", " ", ""];

    private readonly int _chunkSize;
    private readonly int _chunkOverlap;

    public RecursiveTextSplitter(int chunkSize, int chunkOverlap)
    {
        if (chunkSize <= 0)
            throw new ArgumentOutOfRangeException(nameof(chunkSize));
        if (chunkOverlap < 0 || chunkOverlap > chunkSize)
            throw new ArgumentOutOfRangeException(nameof(chunkOverlap));

        _chunkSize = chunkSize;
        _chunkOverlap = chunkOverlap;
    }

    public IReadOnlyList<string> Split(string text)
    {
        return SplitText(text, Separators);
    }

    private List<string> SplitText(string text, ReadOnlySpan<string> separators)
    {
        var separator = separators[^1];
        var remainingSeparators = ReadOnlySpan<string>.Empty;

        for (var i = 0; i < separators.Length; i++)
        {
            var candidate = separators[i];
            if (candidate.Length == 0)
            {
                separator = candidate;
                break;
            }

            if (text.Contains(candidate, StringComparison.Ordinal))
            {
                separator = candidate;
                remainingSeparators = separators[(i + 1)..];
                break;
            }
        }

        var chunks = new List<string>();
        var pending = new List<string>();

        foreach (var piece in SplitKeepingSeparator(text, separator))
        {
            if (Length(piece) < _chunkSize)
            {
                pending.Add(piece);
                continue;
            }

            if (pending.Count > 0)
            {
                chunks.AddRange(Merge(pending));
                pending.Clear();
            }

            if (remainingSeparators.IsEmpty)
                chunks.Add(piece);
            else
                chunks.AddRange(SplitText(piece, remainingSeparators));
        }

        if (pending.Count > 0)
            chunks.AddRange(Merge(pending));

        return chunks;
    }

    /// <summary>
    /// Splits on the separator and keeps it at the start of every piece after the first one.
    /// An empty separator splits into single characters.
    /// </summary>
    private static List<string> SplitKeepingSeparator(string text, string separator)
    {
        var pieces = new List<string>();

        if (separator.Length == 0)
        {
            foreach (var rune in text.EnumerateRunes())
                pieces.Add(rune.ToString());
            return pieces;
        }

        var parts = text.Split(separator);
        if (parts[0].Length > 0)
            pieces.Add(parts[0]);

        for (var i = 1; i < parts.Length; i++)
            pieces.Add(separator + parts[i]);

        return pieces;
    }

    /// <summary>
    /// Joins consecutive pieces into chunks of at most the chunk size, carrying the tail of
    /// each chunk over to the next one as overlap.
    /// </summary>
    private List<string> Merge(List<string> pieces)
    {
        var chunks = new List<string>();
        var current = new List<string>();
        var total = 0;

        foreach (var piece in pieces)
        {
            var length = Length(piece);

            if (total + length > _chunkSize && current.Count > 0)
            {
                AddJoined(chunks, current);

                while (total > _chunkOverlap || (total + length > _chunkSize && total > 0))
                {
                    total -= Length(current[0]);
                    current.RemoveAt(0);
                }
            }

            current.Add(piece);
            total += length;
        }

        AddJoined(chunks, current);
        return chunks;
    }

    private static void AddJoined(List<string> chunks, List<string> pieces)
    {
        var text = string.Concat(pieces).Trim();
        if (text.Length > 0)
            chunks.Add(text);
    }

    private static int Length(string text)
    {
        var count = 0;
        foreach (var _ in text.EnumerateRunes())
            count++;
        return count;
    }
}
