LAZY EVALUATION

First request:
  intent + deadline

Second request:
  only the relevant follow-up question


SPECULATIVE FAN-OUT

One request:
  intent + deadline
  + subtitle question
  + translation question
  + publication question

Application uses only relevant answers.


LAZY

Request 1:
  State + intent + deadline
       |
       v
  intent selected
       |
       v
Request 2:
  State + relevant follow-up


SPECULATIVE

Request 1:
  State + intent + deadline
        + all follow-ups
       |
       v
Application selects relevant answers


CONFIDENCE-GATED ROUTING

INPUT
  |
  v
JEV CHOICE: INTENT
  |
  v
CONFIDENCE POLICY
  |
  +-- LOW --------> Human Review
  |
  +-- MEDIUM -----> Clarification
  |
  +-- HIGH -------> Risk-Sensitive Policy
                          |
                          +-- Subtitle -> Automatic Route
                          |
                          +-- Translation -> Automatic Route
                          |
                          +-- Publication -> Human Approval
                          |
                          +-- Insufficient -> Verification


COMPOSITE SCORING

JEV                     PYTHON APPLICATION

fit                     normalize
intent                  apply weights
urgency                 composite score
buying_signal           risk gate
risk                    priority


Jev signals
    |
    v
Normalization
    |
    v
Business weights
    |
    v
Composite score
    |
    v
Risk policy
    |
    v
Sales priority
