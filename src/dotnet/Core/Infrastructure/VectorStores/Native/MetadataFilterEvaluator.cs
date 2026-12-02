using System.Collections;

namespace Rag.Candidates.Core.Infrastructure.VectorStores.Native;

public static class MetadataFilterEvaluator
{
    private const string OperatorGte = "$gte";
    private const string OperatorIn = "$in";
    private const string OperatorAnd = "$and";

    public static bool Matches(Dictionary<string, object> metadata, Dictionary<string, object> filter)
    {
        foreach (var (key, value) in filter)
        {
            if (key == OperatorAnd)
            {
                if (!MatchesAll(metadata, value))
                    return false;

                continue;
            }

            if (!metadata.TryGetValue(key, out var metaValue))
                return false;

            if (value is Dictionary<string, object> operators)
            {
                if (!MatchesOperators(metaValue, operators))
                    return false;
            }
            else if (!Equals(metaValue?.ToString(), value?.ToString()))
            {
                return false;
            }
        }

        return true;
    }

    private static bool MatchesAll(Dictionary<string, object> metadata, object conditions)
    {
        if (conditions is not IEnumerable conditionList)
            return false;

        foreach (var condition in conditionList)
        {
            if (condition is not Dictionary<string, object> conditionDict)
                return false;

            if (!Matches(metadata, conditionDict))
                return false;
        }

        return true;
    }

    private static bool MatchesOperators(object? metaValue, Dictionary<string, object> operators)
    {
        foreach (var (op, opValue) in operators)
        {
            if (op == OperatorGte && !MatchesGte(metaValue, opValue))
                return false;

            if (op == OperatorIn && !MatchesIn(metaValue, opValue))
                return false;
        }

        return true;
    }

    private static bool MatchesGte(object? metaValue, object? threshold)
    {
        if (int.TryParse(metaValue?.ToString(), out var metaInt) &&
            int.TryParse(threshold?.ToString(), out var thresholdInt))
        {
            return metaInt >= thresholdInt;
        }

        return true;
    }

    private static bool MatchesIn(object? metaValue, object? allowedValues)
    {
        if (allowedValues is string || allowedValues is not IEnumerable values)
            return false;

        var metaStr = metaValue?.ToString();
        foreach (var allowed in values)
        {
            if (Equals(metaStr, allowed?.ToString()))
                return true;
        }

        return false;
    }
}
