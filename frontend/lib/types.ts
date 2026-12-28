export interface ApiUser {
  id: string;
  email: string;
  display_name: string | null;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: ApiUser | null;
}

export type ValidationStatus = "pending" | "valid" | "invalid" | "warning";

export interface ValidationIssue {
  severity: string;
  code: string;
  message: string;
}

export interface ValidationReport {
  is_valid: boolean;
  status: ValidationStatus;
  total_rows: number;
  inferred_timeframe: string | null;
  issues: ValidationIssue[];
  summary: Record<string, number | null>;
}

export interface Dataset {
  id: string;
  timeframe: string;
  start_date: string | null;
  end_date: string | null;
  row_count: number;
  validation_status: ValidationStatus;
  validation_report: ValidationReport | null;
  original_file_path: string | null;
  created_at: string;
}

export interface DatasetList {
  items: Dataset[];
  total: number;
}

export interface UploadResponse {
  dataset: Dataset;
  validation: ValidationReport;
}

export interface TailRisk {
  var: number | null;
  cvar: number | null;
}

export interface Metrics {
  initial_capital: number;
  final_equity: number | null;
  total_return: number | null;
  bars: number;
  periods_per_year: number | null;
  cagr: number | null;
  max_drawdown: number;
  max_drawdown_duration_bars: number;
  annualized_volatility: number | null;
  sharpe_ratio: number | null;
  sortino_ratio: number | null;
  calmar_ratio: number | null;
  historical_var_per_bar: Record<string, TailRisk>;
  num_trades: number;
  win_rate: number | null;
  average_win: number | null;
  average_loss: number | null;
  profit_factor: number | null;
  expectancy_per_trade: number | null;
  total_commission: number | null;
  total_slippage_cost: number | null;
}

export interface BacktestResults {
  strategy_type: string;
  parameters: Record<string, unknown>;
  timeframe: string;
  bars_used: number;
  metrics: Metrics;
  equity_curve: { timestamps: string[]; values: number[] };
  trade_returns: number[];
  warnings: string[];
  assumptions: string[];
}

export interface BacktestRun {
  id: string;
  config_id: string;
  status: "pending" | "running" | "completed" | "failed";
  started_at: string | null;
  completed_at: string | null;
  results: BacktestResults;
  error_message: string | null;
}

export interface Trade {
  id: string;
  entry_time: string;
  exit_time: string | null;
  direction: "long" | "short";
  entry_price: number;
  exit_price: number | null;
  quantity: number;
  pnl: number;
  commission: number;
  slippage: number;
}

export interface MonteCarloResults {
  method: "bootstrap" | "shuffle";
  num_simulations: number;
  num_trades: number;
  seed: number | null;
  initial_capital: number;
  final_equity: { mean: number; std: number; percentiles: Record<string, number> };
  max_drawdown: { mean: number; percentiles: Record<string, number> };
  probability_of_profit: number;
  ruin_drawdown_threshold: number;
  probability_of_ruin: number;
  confidence_levels: Record<string, { worst_case_total_return: number; worst_case_max_drawdown: number }>;
  equity_fan: { trade_index: number[]; p5: number[]; p25: number[]; p50: number[]; p75: number[]; p95: number[] };
}

export interface MonteCarloRun {
  id: string;
  backtest_run_id: string;
  num_simulations: number;
  status: string;
  results: MonteCarloResults;
}

export interface PropProfile {
  id: string;
  name: string;
  account_size: number;
  profit_target_pct: number;
  max_daily_drawdown_pct: number;
  max_total_drawdown_pct: number;
  time_limit_days: number | null;
  min_trading_days: number;
  rules: { trailing_drawdown?: boolean };
}

export interface ChallengeReplay {
  status: string;
  end_day: number | null;
  final_balance: number;
  profit_pct: number;
  worst_daily_loss: number;
  worst_total_loss: number;
  trades: number;
  calendar_days_spanned: number;
}

export interface ChallengeMonteCarlo {
  method: string;
  num_simulations: number;
  num_trades: number;
  seed: number | null;
  pass_probability: number;
  outcome_breakdown: Record<string, number>;
  median_days_to_pass: number | null;
  final_balance_percentiles: Record<string, number>;
  worst_daily_loss_p95: number;
  worst_total_loss_p95: number;
}

export interface PropScalePoint {
  scale: number;
  pass_probability: number;
  daily_breach_probability: number;
  total_breach_probability: number;
  breach_probability: number;
  incomplete_probability: number;
  median_days_to_pass: number | null;
  avg_loss_pct: number;
  p95_loss_pct: number;
}

export interface PropDirectionSide {
  count: number;
  win_rate: number;
  net_pnl: number;
  profit_factor: number | null;
  avg_quantity: number;
}

export interface PropRiskPlan {
  verdict: "negative_edge" | "scale_down" | "scale_up" | "optimal_near_baseline";
  headline: string;
  has_positive_edge: boolean;
  edge_stats: {
    win_rate: number;
    avg_win_pct: number;
    avg_loss_pct: number;
    p95_loss_pct: number;
    worst_loss_pct: number;
    payoff_ratio: number | null;
    breakeven_win_rate: number | null;
    profit_factor: number | null;
    expectancy_pct: number;
    historical_max_losing_streak: number;
    p95_losing_streak: number;
  };
  sizing: {
    recommended_scale: number;
    max_pass_scale: number;
    funded_phase_scale: number;
    recommended_pass_probability: number;
    recommended_breach_probability: number;
    baseline_pass_probability: number;
    baseline_breach_probability: number;
    target_avg_loss_pct: number;
    target_avg_loss_usd: number;
    target_p95_loss_pct: number;
    target_p95_loss_usd: number;
  };
  guardrails: {
    daily_stop_pct: number;
    daily_stop_usd: number;
    max_losses_per_day: number;
    derisk_drawdown_pct: number;
    derisk_drawdown_usd: number;
    recovery_drawdown_pct: number;
    recovery_drawdown_usd: number;
    losses_to_breach_total_at_1x: number | null;
    losses_to_breach_total_at_recommended: number | null;
  };
  direction_summary?: {
    long?: PropDirectionSide;
    short?: PropDirectionSide;
  } | null;
  scale_sweep: PropScalePoint[];
  action_items: string[];
}

export interface PropSimulation {
  id: string;
  prop_firm_profile_id: string | null;
  created_at: string;
  data: {
    profile: { name: string; account_size: number; trailing_drawdown: boolean };
    historical_replay: ChallengeReplay;
    monte_carlo: ChallengeMonteCarlo;
    risk_plan?: PropRiskPlan;
    warnings: string[];
    assumptions: string[];
  };
}

export interface AsyncBacktestResponse {
  run: BacktestRun;
  task_id: string;
}

export interface ComparedRun {
  id: string;
  label: string;
  strategy_type: string;
  parameters: Record<string, unknown>;
  timeframe: string;
  completed_at: string | null;
  metrics: Metrics;
}

export interface CompareResponse {
  runs: ComparedRun[];
  normalized_equity: Array<{ id: string; label: string; timestamps: string[]; values: number[] }>;
  correlation_matrix: {
    labels: string[];
    ids: string[];
    values: Array<Array<number | null>>;
  };
}
