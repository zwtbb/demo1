# Event Schema

All v2 events use the same base fields:

- `event_id`
- `event_type`
- `timestamp`
- `session_id`
- `query_id`
- `sample_id`
- `dataset_source`
- `experiment_group`
- `metadata_json`

Supported events:

- `session_start`
- `query_submit`
- `retrieval_done`
- `tool_call_start`
- `tool_call_end`
- `answer_returned`
- `evaluator_done`
- `thumb_up`
- `thumb_down`
- `regenerate`
- `followup_query`
- `session_end`

For public benchmark data, events are replayed as offline evaluation events. They are not real user sessions and must not be used for DAU, retention, or engagement claims.
