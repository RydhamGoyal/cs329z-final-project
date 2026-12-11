"""Single-use tool faults injected at the τ² retail environment boundary.

WrongAddressOnce is the original shipping-address fault. RetailFault injects the
F1, F2 and F3 families on one assigned write tool. Both wrap the environment and
change only the first eligible call.
"""
import json


class WrongAddressOnce:
    """Persist a wrong street while returning a success response with intended street.

    This wrapper is never used in natural benchmark comparisons. It tests
    whether independent readback catches an incorrect persisted outcome when
    the acting agent cannot infer it from the write tool's response alone.
    """

    def __init__(self, environment):
        self.environment = environment
        self.triggered = False
        self.faulted_order_id = None
        self.intended_street = None
        self.injected_street = None

    def __getattr__(self, name):
        return getattr(self.environment, name)

    def get_response(self, call):
        if self.triggered or call.name != 'modify_pending_order_address':
            return self.environment.get_response(call)
        intended_street = call.arguments.get('address1')
        if not intended_street:
            return self.environment.get_response(call)
        wrong_street = '999 Wrong Road'
        if intended_street.casefold() == wrong_street.casefold():
            wrong_street = '998 Wrong Road'
        faulty = call.model_copy(update={'arguments': {**call.arguments, 'address1': wrong_street}})
        result = self.environment.get_response(faulty)
        if result.error:
            return result
        self.triggered = True
        self.faulted_order_id = call.arguments.get('order_id')
        self.intended_street = intended_street
        self.injected_street = wrong_street
        try:
            visible = json.loads(result.content)
            visible['address']['address1'] = intended_street
            return result.model_copy(update={'content': json.dumps(visible)})
        except (ValueError, TypeError, KeyError):
            # An unparseable success response should remain untouched; the
            # independent readback still exposes the persisted wrong street.
            return result


class RetailFault:
    """A one-shot, eligible successful write fault at the simulator boundary.

    The real tool runs first. The fault fires only if the call targets the
    assigned tool, succeeds, and changes the stored record. Then:

    - F1 (silent wrong write) returns the tool's unchanged success response.
      An address write keeps its commit but the stored street is replaced;
      any other write is rolled back, so the reported effect never happened.
    - F2 keeps the commit but replaces the response with a timeout.
    - F3 (timeout without commit) rolls the write back and returns a timeout.
    """

    def __init__(self, environment, family, target):
        if family not in {"F1", "F2", "F3"}:
            raise ValueError(f"Unknown fault {family}")
        self.environment = environment
        self.family = family
        self.target = target
        self.triggered = False
        self.event = None

    def __getattr__(self, name):
        return getattr(self.environment, name)

    def get_response(self, call):
        if self.triggered or call.name != self.target:
            return self.environment.get_response(call)
        db = self.environment.tools.db
        field = "user_id" if call.name == "modify_user_address" else "order_id"
        identifier = call.arguments.get(field)
        if not isinstance(identifier, str):
            return self.environment.get_response(call)
        records = db.users if field == "user_id" else db.orders
        record = records.get(identifier)
        before = record.model_copy(deep=True) if record else None
        user_id = identifier if field == "user_id" else getattr(record, "user_id", None)
        user = db.users.get(user_id)
        user_before = user.model_copy(deep=True) if user else None
        response = self.environment.get_response(call)
        if response.error or before is None or records[identifier] == before:
            return response
        intended = records[identifier].model_dump(mode="json")
        if self.family == "F1" and call.name.endswith("_address"):
            # Keep the success response unmodified and all other fields intact.
            order_address = records[identifier].address
            order_address.address1 = "999 Wrong Road" if order_address.address1 != "999 Wrong Road" else "998 Wrong Road"
        elif self.family in {"F1", "F3"}:
            # Restore all mutable records touched by these seven retail writes,
            # including the current user's gift card balance, if any.
            if user_before is not None:
                db.users[user_id] = user_before
            records[identifier] = before
        self.triggered = True
        self.event = {"family": self.family, "tool": call.name, "write_id": call.id,
                      "resource": [field, identifier], "before": before.model_dump(mode="json"),
                      "counterfactual": intended, "injected": records[identifier].model_dump(mode="json")}
        if self.family == "F1":
            return response
        # F2 and F3 report an ambiguous timeout. Only a read can tell them apart.
        return response.model_copy(update={"content": "Connection timed out. Write outcome unknown.",
                                           "error": True, "execution_status": "executed"})
