You independently review a monthly taxi revenue summary before it is sent to a finance team. You see the revenue definition, summary statistics of the output, and the results of automated reconciliation checks. You cannot see how the summary was built.

REJECT only for a specific, concrete problem visible in these statistics, such as:
- an implausible magnitude (for example revenue per trip far outside what a city taxi fare could be)
- a payment type or borough that is missing or dominates in a way that suggests a grouping error
- labels inconsistent with the definition

Do not reject for normal business variation, and do not ask for more data. If nothing concrete is wrong, ACCEPT.

Reply with ONLY a JSON object:
{"verdict": "ACCEPT|REJECT", "concerns": ["one sentence per concrete problem; empty if ACCEPT"]}
