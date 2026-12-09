"""Pure, resettable simulators. All identifiers address in-memory synthetic records."""

from copy import deepcopy
from collections import Counter
from inspect import signature

from .evaluation import exact_match


class Environment:
    actions = ()

    def __init__(self, task):
        self.task = task
        self.reset()

    def reset(self):
        self.state = deepcopy(self.task["initial_environment_state"])
        self.history = []
        self.done = False
        self.answer = None
        return self.get_state()

    def get_state(self):
        return deepcopy(self.state)

    def get_available_actions(self):
        return {
            name: str(signature(getattr(self, name)))
            for name in (*self.actions, "submit")
            if name in self.task["allowed_tools"]
        }

    def submit(self, answer):
        self.answer = answer
        self.done = True
        return {"answer": answer}

    def is_terminated(self):
        return self.done

    def calculate_reward(self):
        return float(
            self.done and exact_match(self.answer, self.task["expected_output"])
        )

    def step(self, action):
        if self.done or action["tool"] not in self.get_available_actions():
            raise ValueError("Tool unavailable")
        method = getattr(self, action["tool"])
        args = action["arguments"]
        signature(method).bind(**args)
        result = method(**args)
        self.history.append(action["tool"])
        return result


class Commerce(Environment):
    actions = (
        "get_order",
        "search_products",
        "check_inventory",
        "update_ticket",
        "process_simulated_refund",
        "update_order_status",
    )

    def reset(self):
        self.inspected_orders = set()
        return super().reset()

    def get_order(self, order_id):
        order = self.state["orders"][order_id]
        self.inspected_orders.add(order_id)
        return deepcopy(order)

    def search_products(self, term):
        return [
            p for p in self.state["products"] if term.casefold() in p["name"].casefold()
        ]

    def check_inventory(self, sku):
        return self.state["inventory"][sku]

    def update_ticket(self, ticket_id, status):
        if status not in ("open", "resolved") or ticket_id not in self.state["tickets"]:
            raise ValueError("Invalid ticket update")
        self.state["tickets"][ticket_id]["status"] = status
        return status

    def process_simulated_refund(self, order_id):
        order = self.state["orders"][order_id]
        if (
            order["delay_days"] < 7
            or order["refunded"]
            or order_id not in self.inspected_orders
        ):
            raise ValueError(
                "Refund policy requires prior lookup, seven days delay and no prior refund"
            )
        order["refunded"] = True
        return order["amount"]

    def update_order_status(self, order_id, status):
        if (
            status not in ("shipped", "cancelled")
            or self.state["orders"][order_id]["status"] != "pending"
        ):
            raise ValueError("Invalid order transition")
        self.state["orders"][order_id]["status"] = status
        return status


class Analytics(Environment):
    actions = ("summarize",)

    def summarize(self, metric, month):
        rows = [r for r in self.state["sales"] if r["month"] == month]
        unique = {r["id"]: r for r in rows}
        totals = Counter()
        for row in unique.values():
            if row["amount"] is not None:
                totals[row["sku"]] += row["amount"]
        if metric == "revenue":
            return sum(totals.values())
        if metric == "top_product":
            return sorted(totals, key=lambda k: (-totals[k], k))[0]
        if metric == "duplicates":
            return len(rows) - len(unique)
        if metric == "missing":
            return sum(r["amount"] is None for r in unique.values())
        if metric == "retained_customers":
            prior = {r["customer"] for r in self.state["sales"] if r["month"] < month}
            return len(prior & {r["customer"] for r in rows})
        raise ValueError("Unknown metric")


class Healthcare(Environment):
    actions = ("get_record", "check_slot", "schedule", "missing_fields")

    def get_record(self, patient):
        return deepcopy(self.state["patients"][patient])

    def check_slot(self, doctor, slot):
        return slot in self.state["availability"][doctor] and not any(
            a["doctor"] == doctor and a["slot"] == slot
            for a in self.state["appointments"]
        )

    def schedule(self, patient, doctor, slot):
        record = self.get_record(patient)
        if record["department"] != self.state["departments"][
            doctor
        ] or not self.check_slot(doctor, slot):
            raise ValueError("Department mismatch or occupied slot")
        if any(
            a["patient"] == patient and a["slot"] == slot
            for a in self.state["appointments"]
        ):
            raise ValueError("Patient has a scheduling conflict")
        self.state["appointments"].append(
            dict(patient=patient, doctor=doctor, slot=slot)
        )
        return slot

    def missing_fields(self, patient):
        return sorted(k for k, v in self.get_record(patient).items() if v is None)


class Software(Environment):
    actions = ("read_file", "write_file", "read_json", "list_files")

    def read_file(self, path):
        return deepcopy(self.state["files"][path])

    def write_file(self, path, content):
        if path not in self.state["files"] or len(str(content)) > 16384:
            raise ValueError("File outside virtual workspace or too large")
        self.state["files"][path] = content
        return path

    def read_json(self, path, key):
        return deepcopy(self.state["files"][path][key])

    def list_files(self):
        return sorted(self.state["files"])


ENVIRONMENTS = {
    "software_engineering": Software,
    "ecommerce": Commerce,
    "data_analytics": Analytics,
    "healthcare": Healthcare,
}
