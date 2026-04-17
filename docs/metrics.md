# lilP Metrics

## North Star

- `Daily Plan Completion Rate`
  - Definition: the percentage of days where the user completes the highest-priority recommended action from the daily plan.

## Product Adoption

- `Daily Plan Open Rate`
  - Did the user view the daily plan message?
- `Profile Completion Rate`
  - Has the user filled the required profile fields?
- `Active Goal Coverage`
  - Is there a current active goal defined?

## Planning Quality

- `Suggestion Adoption Rate`
  - How often the user follows the main recommendation.
- `Suggestion Helpfulness Score`
  - Simple self-report such as helpful, neutral, not helpful.
- `Confidence Coverage`
  - Percentage of daily plans that include freshness and confidence labels.

## Data Quality

- `Whoop Freshness`
  - Number of days since last import.
- `Context Note Coverage`
  - Number of active notes used in a daily plan.
- `Plan Input Completeness`
  - Whether profile, goal, and recent wearable data were available.

## Reliability

- `Daily Plan Delivery Success`
  - Did the morning plan send successfully?
- `Import Success Rate`
  - How often Whoop CSV imports complete without manual fixes.
- `Parsing Error Rate`
  - Failed attempts for structured commands such as `/lift`.

## Safety

- `Conservative Fallback Trigger Rate`
  - How often the system downgraded because data was stale or weak.
- `Escalation Trigger Count`
  - How often the system used a higher-risk safeguard response.
