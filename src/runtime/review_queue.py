"""Schedule independent local reviews without letting errors certify dependents."""

from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from graphlib import TopologicalSorter

from pace.runtime.agent_environment import parallel_role_slot
from pace.runtime.processes import cancellable_model_calls


def run_reviews(root, dependencies, check, limit):
    if not dependencies:
        return True
    if type(limit) is not int or limit < 1:
        raise ValueError("invalid review concurrency limit")
    order = TopologicalSorter(dependencies)
    order.prepare()  # Cycles are a dependency error, never a successful review.
    failed = set()
    indices = {ref: i for i, ref in enumerate(dependencies, 1)}

    def invoke(ref):
        with parallel_role_slot(indices[ref]):
            return check(ref)

    with cancellable_model_calls(root) as calls:
        with ThreadPoolExecutor(max_workers=min(len(dependencies), limit),
                                thread_name_prefix="finding-review") as pool:
            running = {}
            try:
                while order.is_active():
                    for ref in order.get_ready():
                        if failed.intersection(dependencies[ref]):
                            failed.add(ref)
                            order.done(ref)
                        else:
                            running[pool.submit(invoke, ref)] = ref
                    if running:
                        for future in wait(running, return_when=FIRST_COMPLETED).done:
                            ref = running.pop(future)
                            if not future.result():
                                failed.add(ref)
                            order.done(ref)
            except BaseException:
                calls.cancel()
                for future in running:
                    future.cancel()
                raise
    return not failed
