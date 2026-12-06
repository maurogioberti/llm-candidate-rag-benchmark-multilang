using Rag.Candidates.Core.Domain.Configuration;
using Rag.Candidates.Core.Domain.Entities;
using Rag.Candidates.Core.Domain.Enums;

namespace Rag.Candidates.Core.Application.Services;

public sealed class VectorMetadataBuilder
{
    private const double MinPreparedScore = 60;
    private const string PrimarySkillsSeparator = ",";

    private static readonly HashSet<SeniorityLevel> PreparedSeniorityLevels = new()
    {
        SeniorityLevel.Mid,
        SeniorityLevel.Senior,
        SeniorityLevel.Lead,
        SeniorityLevel.Principal,
        SeniorityLevel.Staff
    };

    private readonly VectorMetadataConfig _config;
    private readonly PrimarySkillsExtractor _skillsExtractor;

    public VectorMetadataBuilder(VectorMetadataConfig config)
    {
        _config = config;
        _skillsExtractor = new PrimarySkillsExtractor(config);
    }

    public Dictionary<string, object> BuildCandidateMetadata(
        CandidateRecord candidate,
        string candidateId,
        string englishLevel,
        int englishLevelNum)
    {
        var metadata = new Dictionary<string, object>
        {
            [_config.FieldType] = _config.TypeCandidate,
            [_config.FieldCandidateId] = candidateId,
            [_config.FieldEnglishLevel] = englishLevel,
            [_config.FieldEnglishLevelNum] = englishLevelNum,
            [_config.FieldPrepared] = IsPrepared(candidate)
        };
        
        // Only set fullname if it exists and is not empty
        // NEVER fallback to candidateId during indexing
        if (!string.IsNullOrWhiteSpace(candidate.GeneralInfo?.Fullname))
        {
            var fullname = candidate.GeneralInfo.Fullname.Trim();
            if (fullname != candidateId)
            {
                metadata[_config.FieldFullname] = fullname;
            }
            else
            {
                Console.WriteLine($"[WARNING] Fullname equals candidateId for {candidateId}, NOT storing in metadata");
            }
        }

        if (candidate.GeneralInfo != null)
        {
            if (candidate.GeneralInfo.SeniorityLevel.HasValue)
                metadata[_config.FieldSeniorityLevel] = candidate.GeneralInfo.SeniorityLevel.Value.ToString();

            if (candidate.GeneralInfo.YearsExperience.HasValue)
                metadata[_config.FieldYearsExperience] = candidate.GeneralInfo.YearsExperience.Value;

            if (candidate.GeneralInfo.RelevantYears.HasValue)
                metadata[_config.FieldRelevantYears] = candidate.GeneralInfo.RelevantYears.Value;

            if (!string.IsNullOrEmpty(candidate.GeneralInfo.MainIndustry))
                metadata[_config.FieldMainIndustry] = candidate.GeneralInfo.MainIndustry;
        }

        var primarySkills = _skillsExtractor.Extract(candidate);
        metadata[_config.FieldPrimarySkills] = string.Join(PrimarySkillsSeparator, primarySkills);

        return metadata;
    }

    private static bool IsPrepared(CandidateRecord candidate)
    {
        var hasPreparedScore = candidate.Scores?.GeneralScore >= MinPreparedScore;
        var seniorityLevel = candidate.GeneralInfo?.SeniorityLevel;
        var hasPreparedSeniority = seniorityLevel.HasValue && PreparedSeniorityLevels.Contains(seniorityLevel.Value);

        return hasPreparedScore || hasPreparedSeniority;
    }
}
