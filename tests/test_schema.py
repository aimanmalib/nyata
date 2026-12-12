import pytest
from pydantic import ValidationError

from nyata.schema import BoundRef, Claim, Finding, Provenance, Status


def _finding(**kw):
    base = dict(
        rule_id="PV-01",
        status="possible",
        claim="300 W panel",
        formula="eta = P / (A x G)",
        substitution="300 / (0.5 x 1000)",
        message_key="pv01.ok",
    )
    base.update(kw)
    return Finding(**base)


def test_five_statuses_exactly():
    assert {s.value for s in Status} == {
        "possible",
        "impossible",
        "inconsistent",
        "unsupported",
        "unverifiable",
    }


def test_impossible_needs_a_sourced_bound():
    with pytest.raises(ValidationError):
        _finding(status="impossible")
    f = _finding(
        status="impossible",
        bound=BoundRef(
            name="eta_certified_max",
            value=0.344,
            unit="fraction",
            source_url="https://doi.org/10.1016/j.joule.2026.102494",
        ),
    )
    assert f.status is Status.IMPOSSIBLE


@pytest.mark.parametrize("rule_id", ["PV1", "pv-01", "PV-001", "PVX-01", ""])
def test_rule_id_shape(rule_id):
    with pytest.raises(ValidationError):
        _finding(rule_id=rule_id)


def test_quote_provenance_needs_text():
    with pytest.raises(ValidationError):
        Provenance(kind="quote")
    assert Provenance(kind="quote", quote="300W").quote == "300W"


@pytest.mark.parametrize("bbox", [(0.5, 0.1, 0.4, 0.2), (0.1, 0.1, 1.2, 0.2), (0.1, 0.3, 0.2, 0.3)])
def test_image_region_bbox_must_be_a_real_box(bbox):
    with pytest.raises(ValidationError):
        Provenance(kind="image_region", image_index=0, bbox=bbox)


def test_image_region_ok():
    p = Provenance(kind="image_region", image_index=1, bbox=(0.1, 0.2, 0.3, 0.4))
    assert p.bbox == (0.1, 0.2, 0.3, 0.4)


def test_assumption_must_say_what():
    with pytest.raises(ValidationError):
        Provenance(kind="assumption")


def test_claim_rejects_unknown_fields():
    with pytest.raises(ValidationError):
        Claim(
            id="p",
            component="panel",
            field="pmax_w",
            value=1,
            unit="W",
            provenance=Provenance(kind="user"),
            verdict="possible",
        )
