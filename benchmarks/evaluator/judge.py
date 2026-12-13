import json
import httpx
from pathlib import Path
from typing import List, Dict, Any
from dataclasses import dataclass, asdict, field
import statistics
import logging
import traceback
from datetime import datetime

from .config import EvaluatorConfig, ASK_ORDER_ALTERNATE, ASK_ORDER_PYTHON_FIRST
from .http_client import ChatbotClient
from .scoring import ScoringStrategyFactory, ScoringStrategy, determine_winner


WINNER_DOTNET = "dotnet"
WINNER_PYTHON = "python"
WINNER_TIE = "tie"
WINNER_ERROR = "error"


@dataclass
class RunDetail:
    """Single judge run result."""
    run_index: int
    dotnet_score: float
    python_score: float
    winner: str
    comment: str


@dataclass
class EvaluationResult:
    prompt_id: str
    question: str
    dotnet_response: str
    python_response: str
    dotnet_score: float
    python_score: float
    winner: str 
    judge_comment: str
    judge_runs: int = 1
    dotnet_score_std: float = 0.0
    python_score_std: float = 0.0
    agreement_pct: float = 100.0
    run_details: List[RunDetail] = field(default_factory=list)
    asked_first: str = WINNER_DOTNET

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class JudgeEvaluator:
    PROMPTS_FILE = "quality-prompts.json"
    PROMPTS_KEY = "hr_evaluation_prompts"
    
    def __init__(self, config: EvaluatorConfig):
        self.config = config
        self.dotnet_client = ChatbotClient(config.dotnet_url, config.api_timeout)
        self.python_client = ChatbotClient(config.python_url, config.api_timeout)
        self.scoring_strategy = self._create_scoring_strategy()
        self.prompts = self._load_prompts()
        self._setup_logging()
    
    def _create_scoring_strategy(self) -> ScoringStrategy:
        return ScoringStrategyFactory.create(
            provider=self.config.judge_provider,
            temperature=self.config.temperature,
            tie_tolerance=self.config.tie_tolerance,
            heuristic_tie_tolerance=self.config.heuristic_tie_tolerance,
            openai_timeout=self.config.openai_timeout,
            ollama_timeout=self.config.ollama_timeout,
            openai_api_key=self.config.openai_api_key,
            openai_model=self.config.openai_model,
            ollama_host=self.config.ollama_host,
            ollama_model=self.config.ollama_model,
            ollama_num_ctx=self.config.ollama_num_ctx
        )
    
    def _setup_logging(self) -> None:
        """Setup logging infrastructure for error tracking."""
        log_dir = Path(self.config.log_directory)
        log_dir.mkdir(exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file = log_dir / f"evaluation_{timestamp}.log"
        
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file, encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)
        self.logger.info(f"Evaluation started - Log file: {log_file}")
    
    def _load_prompts(self) -> List[Dict[str, Any]]:
        prompts_path = Path(__file__).parent.parent / self.PROMPTS_FILE
        
        with open(prompts_path, 'r', encoding='utf-8') as file:
            data = json.load(file)
        
        return data[self.PROMPTS_KEY]
    
    async def evaluate_all(self) -> List[EvaluationResult]:
        """Evaluate all prompts across both implementations."""
        results = []
        
        async with httpx.AsyncClient(timeout=self.config.api_timeout) as client:
            for index, prompt in enumerate(self.prompts):
                result = await self._evaluate_single_prompt(client, prompt, index)
                results.append(result)
                print(f"Evaluated: {prompt['id']} - Winner: {result.winner}")
        
        return results
    
    async def _evaluate_single_prompt(
        self,
        client: httpx.AsyncClient,
        prompt: Dict[str, Any],
        index: int = 0
    ) -> EvaluationResult:
        """Evaluate a single prompt with multiple judge runs."""
        question = prompt["question"]
        expected_criteria = prompt.get("expected_criteria", [])

        asked_first = self._asked_first(index)
        if asked_first == WINNER_DOTNET:
            dotnet_response = await self.dotnet_client.ask_question(client, question)
            python_response = await self.python_client.ask_question(client, question)
        else:
            python_response = await self.python_client.ask_question(client, question)
            dotnet_response = await self.dotnet_client.ask_question(client, question)
        
        run_details = []
        failed_runs = 0
        
        for run_idx in range(self.config.judge_runs):
            try:
                run_detail = await self._execute_single_run(
                    question=question,
                    dotnet_response=dotnet_response,
                    python_response=python_response,
                    expected_criteria=expected_criteria,
                    run_idx=run_idx
                )
                run_details.append(run_detail)
                
                if self.config.judge_runs > 1:
                    print(f"  Run {run_idx + 1}/{self.config.judge_runs}: {run_detail.winner}")
                    
            except Exception as e:
                failed_runs += 1
                error_msg = f"Run {run_idx + 1}/{self.config.judge_runs} failed for prompt '{prompt['id']}': {str(e)}"
                
                # Log full traceback to file
                self.logger.error(f"{error_msg}\n{traceback.format_exc()}")
                
                # Print concise warning to console
                print(f"⚠️  {error_msg}")
                
                continue
        
        # Handle failure scenarios (all failed, insufficient successful runs)
        error_result = self._handle_failed_runs(
            prompt=prompt,
            question=question,
            dotnet_response=dotnet_response,
            python_response=python_response,
            run_details=run_details,
            failed_runs=failed_runs
        )
        
        if error_result is not None:
            error_result.asked_first = asked_first
            return error_result
        
        aggregated = self._aggregate_runs(run_details, self.config.tie_tolerance)
        
        return EvaluationResult(
            prompt_id=prompt["id"],
            question=question,
            dotnet_response=dotnet_response,
            python_response=python_response,
            dotnet_score=aggregated["mean_dotnet"],
            python_score=aggregated["mean_python"],
            winner=aggregated["final_winner"],
            judge_comment=run_details[0].comment if run_details else "",
            judge_runs=len(run_details),
            dotnet_score_std=aggregated["std_dotnet"],
            python_score_std=aggregated["std_python"],
            agreement_pct=aggregated["agreement_pct"],
            run_details=run_details,
            asked_first=asked_first
        )

    def _asked_first(self, index: int) -> str:
        """Which API gets the question first. The second call can be answered differently by a local LLM."""
        if self.config.ask_order == ASK_ORDER_PYTHON_FIRST:
            return WINNER_PYTHON
        if self.config.ask_order == ASK_ORDER_ALTERNATE and index % 2 == 1:
            return WINNER_PYTHON
        return WINNER_DOTNET
    
    async def _execute_single_run(
        self,
        question: str,
        dotnet_response: str,
        python_response: str,
        expected_criteria: List[str],
        run_idx: int
    ) -> RunDetail:
        """Execute a single judge evaluation run."""
        evaluation = await self.scoring_strategy.evaluate(
            question=question,
            dotnet_response=dotnet_response,
            python_response=python_response,
            expected_criteria=expected_criteria
        )
        
        dotnet_score = float(evaluation["dotnet_score"])
        python_score = float(evaluation["python_score"])
        
        winner = determine_winner(dotnet_score, python_score, self.config.tie_tolerance)
        
        return RunDetail(
            run_index=run_idx + 1,
            dotnet_score=dotnet_score,
            python_score=python_score,
            winner=winner,
            comment=evaluation.get("comment", "")
        )
    
    def _handle_failed_runs(
        self,
        prompt: Dict[str, Any],
        question: str,
        dotnet_response: str,
        python_response: str,
        run_details: List[RunDetail],
        failed_runs: int
    ) -> EvaluationResult | None:
        """Handle failed runs and return error result if needed, or None to continue."""
        if not run_details:
            error_msg = f"All {self.config.judge_runs} judge runs failed for prompt '{prompt['id']}'"
            self.logger.error(error_msg)
            print(f"❌ {error_msg}")
            
            return EvaluationResult(
                prompt_id=prompt["id"],
                question=question,
                dotnet_response=dotnet_response,
                python_response=python_response,
                dotnet_score=0.0,
                python_score=0.0,
                winner=WINNER_ERROR,
                judge_comment=f"Evaluation failed: All {self.config.judge_runs} runs encountered errors. Check logs for details.",
                judge_runs=self.config.judge_runs,
                dotnet_score_std=0.0,
                python_score_std=0.0,
                agreement_pct=0.0,
                run_details=[]
            )
        
        if len(run_details) < self.config.min_successful_runs:
            error_msg = (
                f"Prompt '{prompt['id']}': Only {len(run_details)}/{self.config.judge_runs} runs succeeded, "
                f"but min_successful_runs={self.config.min_successful_runs}"
            )
            self.logger.error(error_msg)
            print(f"❌ {error_msg}")
            
            return EvaluationResult(
                prompt_id=prompt["id"],
                question=question,
                dotnet_response=dotnet_response,
                python_response=python_response,
                dotnet_score=0.0,
                python_score=0.0,
                winner=WINNER_ERROR,
                judge_comment=f"Insufficient successful runs: {len(run_details)}/{self.config.judge_runs} (minimum: {self.config.min_successful_runs})",
                judge_runs=len(run_details),
                dotnet_score_std=0.0,
                python_score_std=0.0,
                agreement_pct=0.0,
                run_details=run_details
            )
        
        if failed_runs > 0:
            self.logger.warning(f"Prompt '{prompt['id']}': {failed_runs}/{self.config.judge_runs} runs failed")
        
        return None
    
    def _aggregate_runs(self, run_details: List[RunDetail], tie_tolerance: float) -> Dict[str, Any]:
        if not run_details:
            return {
                "mean_dotnet": 0.0,
                "mean_python": 0.0,
                "std_dotnet": 0.0,
                "std_python": 0.0,
                "agreement_pct": 0.0,
                "final_winner": WINNER_TIE
            }
        
        dotnet_scores = [r.dotnet_score for r in run_details]
        python_scores = [r.python_score for r in run_details]
        
        mean_dotnet = statistics.mean(dotnet_scores)
        mean_python = statistics.mean(python_scores)
        
        std_dotnet = statistics.stdev(dotnet_scores) if len(dotnet_scores) > 1 else 0.0
        std_python = statistics.stdev(python_scores) if len(python_scores) > 1 else 0.0
        
        from collections import Counter
        winner_counts = Counter(r.winner for r in run_details)
        majority_winner = winner_counts.most_common(1)[0][0]
        agreement_count = winner_counts[majority_winner]
        agreement_pct = (agreement_count / len(run_details)) * 100
        
        final_winner = determine_winner(mean_dotnet, mean_python, tolerance=tie_tolerance)
        
        return {
            "mean_dotnet": round(mean_dotnet, self.config.score_decimals),
            "mean_python": round(mean_python, self.config.score_decimals),
            "std_dotnet": round(std_dotnet, self.config.std_dev_decimals),
            "std_python": round(std_python, self.config.std_dev_decimals),
            "agreement_pct": round(agreement_pct, self.config.agreement_decimals),
            "final_winner": final_winner
        }
    
    def generate_report(self, results: List[EvaluationResult]) -> str:
        """Generate markdown report from evaluation results."""
        summary = self._generate_summary(results)
        detailed = self._generate_detailed_results(results)
        
        return f"""# LLM-as-a-Judge Evaluation Report

{summary}

## Detailed Results

{detailed}
"""
    
    def _generate_summary(self, results: List[EvaluationResult]) -> str:
        total = len(results)
        dotnet_wins = sum(1 for r in results if r.winner == WINNER_DOTNET)
        python_wins = sum(1 for r in results if r.winner == WINNER_PYTHON)
        ties = sum(1 for r in results if r.winner == WINNER_TIE)
        
        avg_dotnet = sum(r.dotnet_score for r in results) / total
        avg_python = sum(r.python_score for r in results) / total
        
        judge_runs = results[0].judge_runs if results else 1
        avg_agreement = sum(r.agreement_pct for r in results) / total if results else 100.0
        
        summary = f"""## Summary
- Total prompts evaluated: {total}
- Judge runs per prompt: {judge_runs}
- Ask order: {self.config.ask_order}
- .NET wins: {dotnet_wins} ({dotnet_wins/total*100:.1f}%)
- Python wins: {python_wins} ({python_wins/total*100:.1f}%)
- Ties: {ties} ({ties/total*100:.1f}%)

## Average Scores
- .NET: {avg_dotnet:.2f}/10
- Python: {avg_python:.2f}/10"""
        
        if judge_runs > 1:
            summary += f"\n\n## Multi-Run Statistics\n- Average agreement: {avg_agreement:.1f}%"
        
        return summary
    
    def _generate_detailed_results(self, results: List[EvaluationResult]) -> str:
        sections = []
        
        for result in results:
            scores_section = f"""- .NET: {result.dotnet_score}/10
- Python: {result.python_score}/10
- **Winner:** {result.winner.upper()}
- Asked first: {result.asked_first}"""
            
            if result.judge_runs > 1:
                scores_section += f"""\n- .NET std dev: ±{result.dotnet_score_std:.2f}
- Python std dev: ±{result.python_score_std:.2f}
- Agreement: {result.agreement_pct:.1f}%"""
            
            section = f"""
### {result.prompt_id}
**Question:** {result.question}

**Scores:**
{scores_section}

**Judge Comment:** {result.judge_comment}

---"""
            sections.append(section)
        
        return "\n".join(sections)
    
    def save_results(
        self,
        results: List[EvaluationResult],
        output_dir: Path
    ) -> None:
        """Save evaluation results to markdown report and JSON file."""
        output_dir.mkdir(parents=True, exist_ok=True)
        
        report = self.generate_report(results)
        report_path = output_dir / "evaluation_report.md"
        with open(report_path, "w", encoding="utf-8") as file:
            file.write(report)
        
        results_data = [result.to_dict() for result in results]
        json_path = output_dir / "evaluation_results.json"
        with open(json_path, "w", encoding="utf-8") as file:
            json.dump(results_data, file, indent=2, ensure_ascii=False)
        
        print(f"\nResults saved to {output_dir}")
        print(f"Report: {report_path}")
        print(f"JSON: {json_path}")
