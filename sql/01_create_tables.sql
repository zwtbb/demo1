CREATE TABLE IF NOT EXISTS raw_events (
    event_id VARCHAR,
    event_type VARCHAR,
    timestamp TIMESTAMP,
    session_id VARCHAR,
    query_id VARCHAR,
    sample_id VARCHAR,
    dataset_source VARCHAR,
    experiment_group VARCHAR,
    metadata_json VARCHAR
);

CREATE TABLE IF NOT EXISTS dim_dataset_sample (
    sample_id VARCHAR PRIMARY KEY,
    dataset_source VARCHAR,
    task_type VARCHAR,
    domain VARCHAR,
    question VARCHAR,
    positive_context VARCHAR,
    negative_context VARCHAR,
    reference_output VARCHAR,
    hallucination_label VARCHAR,
    quality DOUBLE
);

CREATE TABLE IF NOT EXISTS dim_document (
    doc_id VARCHAR PRIMARY KEY,
    sample_id VARCHAR,
    dataset_source VARCHAR,
    doc_role VARCHAR,
    doc_text VARCHAR
);

CREATE TABLE IF NOT EXISTS dim_session (
    session_id VARCHAR PRIMARY KEY,
    sample_id VARCHAR,
    dataset_source VARCHAR,
    experiment_group VARCHAR,
    session_start_time TIMESTAMP,
    session_end_time TIMESTAMP
);

CREATE TABLE IF NOT EXISTS fact_query (
    query_id VARCHAR PRIMARY KEY,
    session_id VARCHAR,
    sample_id VARCHAR,
    dataset_source VARCHAR,
    experiment_group VARCHAR,
    query_text VARCHAR,
    query_time TIMESTAMP
);

CREATE TABLE IF NOT EXISTS fact_retrieval (
    query_id VARCHAR,
    sample_id VARCHAR,
    experiment_group VARCHAR,
    retriever_name VARCHAR,
    top_k INTEGER,
    positive_rank INTEGER,
    hit_at_1 BOOLEAN,
    hit_at_3 BOOLEAN,
    mrr DOUBLE,
    context_precision DOUBLE,
    context_recall DOUBLE,
    retrieval_latency_ms INTEGER
);

CREATE TABLE IF NOT EXISTS fact_generation (
    query_id VARCHAR,
    sample_id VARCHAR,
    experiment_group VARCHAR,
    prompt_policy VARCHAR,
    output_text VARCHAR,
    refusal_flag BOOLEAN,
    generation_latency_ms INTEGER
);

CREATE TABLE IF NOT EXISTS fact_evaluation (
    query_id VARCHAR,
    sample_id VARCHAR,
    experiment_group VARCHAR,
    dataset_source VARCHAR,
    response_relevancy DOUBLE,
    faithfulness DOUBLE,
    groundedness DOUBLE,
    hallucination_flag BOOLEAN,
    hallucination_type VARCHAR,
    quality DOUBLE,
    evaluator_name VARCHAR
);

CREATE TABLE IF NOT EXISTS fact_feedback (
    query_id VARCHAR,
    sample_id VARCHAR,
    experiment_group VARCHAR,
    thumb_up BOOLEAN,
    thumb_down BOOLEAN,
    regenerate BOOLEAN,
    followup_query BOOLEAN
);

CREATE TABLE IF NOT EXISTS fact_experiment_assignment (
    sample_id VARCHAR,
    experiment_name VARCHAR,
    experiment_group VARCHAR,
    assign_time TIMESTAMP
);

CREATE TABLE IF NOT EXISTS fact_badcase (
    query_id VARCHAR,
    sample_id VARCHAR,
    dataset_source VARCHAR,
    experiment_group VARCHAR,
    final_badcase_tag VARCHAR,
    reason VARCHAR
);
