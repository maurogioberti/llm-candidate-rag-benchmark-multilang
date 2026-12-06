namespace Rag.Candidates.Core.Domain.Entities;

public class Scores
{
    public double? GeneralScore { get; set; }
    public double? ATSCompatibility { get; set; }
    public double? ClarityScore { get; set; }
    public double? FormattingScore { get; set; }
    public double? KeywordDensity { get; set; }
    public double? EnglishProficiency { get; set; }
    public double? SeniorityMatch { get; set; }
    public double? SkillCoverage { get; set; }
    public double? AchievementsQuantification { get; set; }
    public double? SoftSkillsCoverage { get; set; }
}
