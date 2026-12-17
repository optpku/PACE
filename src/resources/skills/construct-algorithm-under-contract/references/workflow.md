# Construct an algorithm under the stated assumptions

## Identify the contract

Read the requested inputs, outputs and guarantees. Identify the admissible
instances, available information and any cost model. Preserve constraints
on randomness, memory, precision or oracle access where imposed. Treat plans,
prior attempts and prototypes as guidance. Check any mathematics you reuse.

## Specify and justify the method

Define how to obtain the output from permitted information. State the
initialization, decisions, transitions and stopping rule the method uses.
At each step distinguish available data from quantities used only in the
analysis. For example, a proof may refer to an unknown optimum even when the
algorithm cannot query it.

Prove well-definedness, correctness and the required termination or limiting
behavior. Establish invariants before using them. Check exceptional cases
and any conditions needed to take the next step. For a randomized algorithm
verify the requested probability or expectation guarantee.

When resource bounds are requested, count all charged operations, including
rejected trials and restarts where applicable. Justify any conversion between
a rate and a cost. An upper bound alone does not establish optimality.

## Hand off the result

Deliver the assigned scope. Research can settle an individual property.
Prover gives the complete algorithm and proof when assembling a candidate.
Use the supplied output format. A proposed method, experiment or unverified
source cannot supply a missing argument.

If an approach fails, identify the exact assumption or step that fails and
the consequence for this method. A general impossibility conclusion needs
an argument covering every method allowed by the question. Refer changes
of strategy to the Director.
