# Technical decision note

**Architecture.** AWS was chosen because the workshop code already targets it. SageMaker runs
training, the model registry and hosting; Bedrock supplies the foundation model, Amazon Nova Lite, through
its Asia Pacific profile. The endpoint is
serverless, so it costs nothing while idle, at the price of a slow first request.
Training runs as a processing job: new accounts have no quota for training jobs, and this small
CPU model does not need one. The API handles
each complaint in one call, replacing the workshop's event chain: fewer parts, and the caller
learns the outcome immediately. The ML model decides routing because it is measurable and
repeatable. The foundation model only writes text for staff; it cannot change the routing.

**Registration and release criteria.** Limits are in `ml/config/release_criteria.json`:

| Criterion | Limit | Why |
|---|---|---|
| Macro-F1 | 0.85 | Small teams count as much as large ones; accuracy would hide them |
| Fraud recall | 0.85 | A missed fraud case is the most costly error |
| Lowest team recall | 0.75 | No team may be badly served |
| Test rows | 1,000 | Prevents a pass on too little evidence |

The locally trained model scores macro-F1 0.954 and fraud recall 0.933. A model trained on 1% of
the data scores 0.545 and 0.167 and is refused. The same gate code runs locally and in the cloud.
Passing only registers a model as *pending*; a person must approve it, and neither GitHub role is
allowed to. The deployment workflow refuses any version that is not approved.

**Foundation model safety.** (1) Personal data is masked in our own code before the text is stored,
logged or sent to any model. (2) A Bedrock guardrail checks input and output for personal data,
harmful content and prompt attacks, and blocks if masking missed something. (3) Output must be
JSON with exactly three fields, an allowed urgency, a length limit and no
invented placeholders. (4) Our policy then rejects
promises of refunds, requests for PINs or OTPs, links, personal data and any number the customer
did not give. Rejected text is never returned or stored.

**Failure handling.** Bedrock gets at most two short attempts within a fixed time budget. If it
fails, routing is kept, the summary is withheld and the case goes to a review queue. If the
classifier fails or is under 50% confident, a person routes the case. If the complaint cannot be
stored or queued, the API returns 503 and never claims it was accepted.

**Rollback.** Run *Deploy approved model* with the previous approved version's ARN. SageMaker
switches the endpoint only once the new configuration is healthy. The workflow then verifies the
rollback: it traces the live endpoint back to its registry version, requires an exact ARN match,
and needs at least 80% correct on a fixed golden set. Next, send one signed API request and mark
the faulty version *Rejected* so that it cannot be redeployed.

**Trade-offs.** One region and one account keep the scope small. In production I would add a
staging endpoint, drift monitoring, a second approver and a trained name-recognition model.
