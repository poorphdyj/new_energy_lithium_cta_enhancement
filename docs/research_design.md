# Research Design

## 中文方案

本研究围绕新能源锂电行业股票池，构建“因子选股 + CTA 趋势控制”的增强策略框架。

### 研究目标

- 建立锂电产业链股票池的日频主因子数据集。
- 使用 Rank IC 和 ICIR 评估候选因子的方向、稳定性和冗余度。
- 构建 ICIR 加权多因子选股组合。
- 构建锂电行业等权指数上的 CTA 趋势择时模块。
- 将多因子选股和 CTA 仓位控制融合，观察风险收益改善。

### 数据来源

- 行情数据：Tushare 日线行情。
- 估值数据：Tushare daily_basic。
- 财务指标：Tushare fina_indicator。
- 数据不随仓库上传，用户需在本地通过脚本重新获取或放入 `data/`。

### 因子类别

- Momentum: 20-day and 60-day momentum.
- Volume: 20-day volume ratio.
- Relative strength: stock return relative to the industry basket.
- Valuation: EP and BP.
- Growth and quality: revenue growth, net profit growth, gross margin, ROE, ROA.
- Risk: negative rolling volatility as low-volatility factor.

### 策略结构

- Multi-factor stock selection: rank stocks by ICIR-weighted factor score.
- CTA overlay: use moving-average trend signal on the lithium industry equal-weight index.
- Fusion strategy: apply CTA exposure to the selected multi-factor portfolio.

### 风险与限制

- 当前股票池是人工选择的行业样本，可能存在幸存者偏差。
- 小样本行业截面的 Rank IC 稳定性有限。
- 回测没有完整模拟停牌、涨跌停、冲击成本和真实成交约束。
- 研究结论不能直接作为投资建议。

## English Design

This research builds a CTA-enhanced multi-factor strategy for a new-energy lithium battery industry stock universe.

The workflow starts with a daily master factor dataset, evaluates factor quality using Rank IC / ICIR, constructs an ICIR-weighted stock-selection portfolio, then overlays a moving-average CTA trend filter based on the equal-weight industry index.

The design emphasizes reproducibility and bias control: signals should be generated using information available at the signal date, while positions should be applied from the next trading day whenever the signal is based on close data.

