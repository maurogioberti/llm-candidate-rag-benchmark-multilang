using System.Text.Json;

namespace Rag.Candidates.Core.Domain.Entities;

public class Candidate
{
    private const string SummaryPrefix = "Summary: ";
    private const string StrengthsPrefix = "Strengths: ";
    private const string AreasToImprovePrefix = "Areas to Improve: ";
    private const string SkillsPrefix = "Skills: ";
    private const string ItemSeparator = "; ";

    public required CandidateRecord CandidateRecord { get; set; }
    public required string CandidateId { get; set; }
    public required Dictionary<string, object> Raw { get; set; }

    public static Candidate FromCandidateRecord(CandidateRecord candidateRecord, string candidateId, Dictionary<string, object>? rawData = null)
    {
        rawData ??= JsonSerializer.Deserialize<Dictionary<string, object>>(JsonSerializer.Serialize(candidateRecord)) ?? new();
        
        return new Candidate
        {
            CandidateRecord = candidateRecord,
            CandidateId = candidateId,
            Raw = rawData
        };
    }

    public string Summary => CandidateRecord.Summary;
    public GeneralInfo? GeneralInfo => CandidateRecord.GeneralInfo;
    public Skill[] SkillMatrix => CandidateRecord.SkillMatrix ?? Array.Empty<Skill>();
    public Scores? Scores => CandidateRecord.Scores;
    public Language[] Languages => CandidateRecord.Languages ?? Array.Empty<Language>();
    public string[] Strengths => CandidateRecord.Strengths ?? Array.Empty<string>();
    public string[] AreasToImprove => CandidateRecord.AreasToImprove ?? Array.Empty<string>();
    public string[] Tips => CandidateRecord.Tips ?? Array.Empty<string>();
    public string? CleanedResumeText => CandidateRecord.CleanedResumeText;

    public string[] ToTextBlocks()
    {
        var blocks = new List<string>();

        if (!string.IsNullOrEmpty(Summary))
        {
            blocks.Add($"{SummaryPrefix}{Summary}");
        }

        if (!string.IsNullOrEmpty(CleanedResumeText))
        {
            blocks.Add(CleanedResumeText);
        }

        if (Strengths.Length > 0)
        {
            blocks.Add($"{StrengthsPrefix}{string.Join(ItemSeparator, Strengths)}");
        }

        if (AreasToImprove.Length > 0)
        {
            blocks.Add($"{AreasToImprovePrefix}{string.Join(ItemSeparator, AreasToImprove)}");
        }

        if (SkillMatrix.Length > 0)
        {
            blocks.Add($"{SkillsPrefix}{string.Join(ItemSeparator, SkillMatrix.Select(DescribeSkill))}");
        }

        return blocks.Where(block => !string.IsNullOrWhiteSpace(block)).ToArray();
    }

    private static string DescribeSkill(Skill skill)
    {
        var description = skill.Name ?? string.Empty;

        if (!string.IsNullOrEmpty(skill.Level))
        {
            description += $" ({skill.Level})";
        }

        if (!string.IsNullOrEmpty(skill.Evidence))
        {
            description += $": {skill.Evidence}";
        }

        return description;
    }
}
