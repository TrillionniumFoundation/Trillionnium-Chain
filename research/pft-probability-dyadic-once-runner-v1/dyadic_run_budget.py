"""Observe original Budget operations without changing numerical limits or values."""
from functools import wraps

from dyadic_run_journal import AuditFault, error_record

MAX_BUDGETS = 512
MAX_TICKS = 1000000
MAX_FAILURES = 128


def counts():
    return {key: 0 for key in ("attempts", "original_invocations", "returns",
                               "raises", "blocked_before_original")}


class BudgetObserver:
    def __init__(self, journal):
        self.journal = journal
        self.methods = {name: counts() for name in ("init", "tick", "fail")}
        self.objects, self.references, self.case_failures = {}, [], {}
        self.categories, self.evidence_failures = {}, 0

    def call_id(self):
        return self.journal.stack[-1] if self.journal.stack else None

    def evidence(self, function):
        try:
            return function()
        except BaseException as error:
            self.evidence_failures += 1
            raise self.journal.fault("budget_observer", error, self.call_id()) from error

    def install(self, common):
        observer = self
        original_init = common.Budget.__init__
        original_tick = common.Budget.tick
        original_fail = common.Budget.fail

        @wraps(original_init)
        def init(instance):
            row = observer.methods["init"]
            row["attempts"] += 1
            if row["attempts"] > MAX_BUDGETS:
                row["blocked_before_original"] += 1
                raise observer.journal.fault("budget_count_limit", AuditFault("budget_count_limit"))
            row["original_invocations"] += 1
            try:
                original_init(instance)
            except BaseException as error:
                row["raises"] += 1
                observer.evidence(lambda: observer.journal.event(
                    "budget_init_raise", call_id=observer.call_id(), error=error_record(error)))
                raise
            row["returns"] += 1
            identifier = len(observer.references)+1
            observer.references.append(instance)
            observer.objects[id(instance)] = {"budget_id": identifier,
                "owner_call_id": observer.call_id(), "case": observer.journal.case,
                "tick": counts(), "categories": {}, "fail": counts()}
            observer.evidence(lambda: observer.journal.event(
                "budget_init", budget_id=identifier, call_id=observer.call_id()))

        @wraps(original_tick)
        def tick(instance, category):
            row = observer.methods["tick"]
            local = observer.objects[id(instance)]
            row["attempts"] += 1
            local["tick"]["attempts"] += 1
            if row["attempts"] > MAX_TICKS:
                row["blocked_before_original"] += 1
                local["tick"]["blocked_before_original"] += 1
                raise observer.journal.fault("tick_limit", AuditFault("tick_limit"),
                                              observer.call_id())
            row["original_invocations"] += 1
            local["tick"]["original_invocations"] += 1
            observer.categories[category] = observer.categories.get(category, 0)+1
            local["categories"][category] = local["categories"].get(category, 0)+1
            try:
                answer = original_tick(instance, category)
            except BaseException as error:
                row["raises"] += 1
                local["tick"]["raises"] += 1
                observer.evidence(lambda: observer.journal.event(
                    "budget_tick_raise", budget_id=local["budget_id"],
                    call_id=observer.call_id(), category=category, error=error_record(error)))
                raise
            row["returns"] += 1
            local["tick"]["returns"] += 1
            return answer

        @wraps(original_fail)
        def fail(instance, code, detail, category="input_invalid"):
            row = observer.methods["fail"]
            local = observer.objects[id(instance)]
            row["attempts"] += 1
            local["fail"]["attempts"] += 1
            by_case = observer.case_failures.setdefault(observer.journal.case,
                {"attempts": 0, "budget_rejections": 0})
            by_case["attempts"] += 1
            invoked = False
            try:
                if row["attempts"] > MAX_FAILURES:
                    raise observer.journal.fault(
                        "budget_failure_limit", AuditFault("budget_failure_limit"), observer.call_id())
                observer.evidence(lambda: observer.journal.event(
                    "budget_fail_begin", budget_id=local["budget_id"],
                    call_id=observer.call_id(), code=code, detail=detail, category=category,
                    operations=instance.operations, categories=dict(instance.categories)))
                row["original_invocations"] += 1
                local["fail"]["original_invocations"] += 1
                invoked = True
                try:
                    answer = original_fail(instance, code, detail, category)
                except BaseException as error:
                    row["raises"] += 1
                    local["fail"]["raises"] += 1
                    by_case["budget_rejections"] += int(
                        category == "budget" and getattr(error, "category", None) == "budget")
                    reference = observer.evidence(lambda: observer.journal.capture(
                        observer.call_id(), "budget_exception:"+str(local["budget_id"]),
                        error_record(error)))
                    observer.evidence(lambda: observer.journal.event(
                        "budget_fail_raise", budget_id=local["budget_id"],
                        call_id=observer.call_id(), capture=reference))
                    raise
                row["returns"] += 1
                local["fail"]["returns"] += 1
                observer.evidence(lambda: observer.journal.event(
                    "budget_fail_return", budget_id=local["budget_id"],
                    call_id=observer.call_id()))
                return answer
            except BaseException:
                if not invoked:
                    row["blocked_before_original"] += 1
                    local["fail"]["blocked_before_original"] += 1
                raise

        common.Budget.__init__, common.Budget.tick, common.Budget.fail = init, tick, fail

    def snapshot(self):
        budgets = []
        for instance in self.references:
            observed = self.objects[id(instance)]
            actual = {"operations": instance.operations,
                      "categories": dict(instance.categories)}
            budgets.append({**observed, "target_state": actual,
                "tick_state_agrees": observed["tick"]["original_invocations"] == actual["operations"]
                and observed["categories"] == actual["categories"]})
        balanced = all(row["attempts"] == row["original_invocations"]+
                       row["blocked_before_original"] and
                       row["original_invocations"] == row["returns"]+row["raises"]
                       for row in self.methods.values())
        return {"method_counts": self.methods, "category_invocations": self.categories,
                "case_failures": self.case_failures, "budgets": budgets,
                "all_tick_states_agree": all(row["tick_state_agrees"] for row in budgets),
                "counter_balanced": balanced, "evidence_failures": self.evidence_failures,
                "normal_tick_events_aggregated_per_budget": True,
                "budget_objects_kept_alive_to_prevent_id_reuse": True,
                "category_counts_are_not_cpu_or_reward_units": True}
