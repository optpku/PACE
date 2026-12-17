# Research framing

Reuse Orientation and the original target contract. Clarify which outcomes
the request requires and what would complete each, with the original
assumptions, domain and quantifiers. Keep permitted alternatives together
in one completion criterion. Preserve any requirement that several properties
hold for the same witness. Record a dependency only if one outcome needs
the other under the request itself. A convenient order of proof can change.
Leave proof mechanisms, intermediate lemmas and route selection to later work.

Write one JSON object to the assigned research_brief.json. For a single
objective or a report, a short {"brief":"..."} is enough.

When distinct required mathematical outcomes can be pursued separately or
one needs another, you may open their DAG in the same file. This example
applies to a request for an algorithm and a bound on its cost.

    {"outcomes":[
      {"id":"construction","completion_target":"Specify the requested construction on the full input domain."},
      {"id":"cost","completion_target":"Establish the requested cost bound for that construction.","requires":["construction"]}
    ]}

State the actual scoped result in each completion_target. Use short distinct
names for new outcomes. In requires list only direct prerequisites needed
together, using names in this graph or previously registered required
outcomes. Omit requires for independent outcomes. Keep the graph acyclic.
Reuse existing nodes without redeclaring them. Include brief only for additional
context. Only the requested mathematical outcomes belong in the graph.
The graph proposes work and grants no proof status.
