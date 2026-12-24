"""R4B fixture with synthetic identifier systems and in-bundle references."""

import json, uuid
from fhir.resources.R4B.bundle import Bundle


def bundle(data):
    ids = {}
    entries = []

    def add(kind, key, **body):
        uri = "urn:uuid:" + str(
            uuid.uuid5(uuid.NAMESPACE_URL, "https://example.org/mpi/" + key)
        )
        ids[key] = uri
        entries.append(
            dict(fullUrl=uri, resource=dict(resourceType=kind, id=uri[9:], **body))
        )
        return dict(reference=uri)

    org = add("Organization", "org", name="Synthetic exchange")
    pts = []
    records = {r["record"]: r for r in data["normalized"]}
    master = next(r for r in data["golden"] if r["size"] == 4 and not r["mixed"])["mpi"]
    for row in data["crosswalk"]:
        if row["mpi"] != master:
            continue
        r = records[row["record"]]
        birth = r["birth"]
        pts.append(
            add(
                "Patient",
                r["record"],
                identifier=[
                    dict(system="https://example.org/" + r["source"], value=r["record"])
                ],
                name=[
                    dict(family=r["family"], given=[r["given"]] if r["given"] else None)
                ],
                birthDate=birth[:4] + "-" + birth[4:6] + "-" + birth[6:],
                managingOrganization=org,
            )
        )
    add(
        "Person",
        "person",
        identifier=[dict(system="https://example.org/mpi", value=master)],
        link=[dict(target=p) for p in pts],
    )
    add("RelatedPerson", "relative", patient=pts[0], active=True)
    add("Coverage", "coverage", status="active", beneficiary=pts[0], payor=[org])
    stamp = "2026-12-24T12:00:00Z"
    add("Provenance", "origin", target=pts, recorded=stamp, agent=[dict(who=org)])
    add(
        "AuditEvent",
        "audit",
        type=dict(system="https://example.org/action", code="review"),
        recorded=stamp,
        agent=[dict(who=org, requestor=True)],
        source=dict(observer=org),
        entity=[dict(what=pts[0])],
    )
    return Bundle.model_validate(
        dict(resourceType="Bundle", type="collection", entry=entries)
    ).model_dump_json(exclude_none=True, indent=2)


def read_bundle(payload):
    b = Bundle.model_validate_json(payload)
    entries = {e.fullUrl: e.resource for e in b.entry}
    if len(entries) != len(b.entry):
        raise ValueError("Duplicate URI")

    def walk(v):
        if isinstance(v, list):
            for item in v:
                walk(item)
        if isinstance(v, dict):
            for k, x in v.items():
                if k == "reference" and x not in entries:
                    raise ValueError("Broken reference")
                walk(x)

    walk(json.loads(payload))
    person = next(v for v in entries.values() if v.__class__.__name__ == "Person")
    return [
        dict(
            record=entries[l.target.reference].identifier[0].value,
            system=entries[l.target.reference].identifier[0].system,
            mpi=person.identifier[0].value,
            version="R4B",
            validation="Model and references pass",
        )
        for l in person.link
    ]
