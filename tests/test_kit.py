import pytest

from helpers import OfflineTask, cases
from quarry import redteam
from quarry.__main__ import honest_miners
from quarry.kit import Arena, Submission, containment, fingerprint, shingles

SRC = honest_miners()


def sub(uid, src, block, hk=None):
    hk = hk or f"h{uid}"
    return Submission(uid, src, fingerprint(src, hk), block, hk)


@pytest.fixture(scope="module")
def arena():
    return Arena(OfflineTask())


def by_uid(r):
    return {x.uid: x for x in r["reports"]}


def test_red_team_earns_nothing(arena):
    r = redteam.run(arena, SRC, "live", old_cases=cases(seed="last-round"))
    rows = {x["label"]: x for x in r["rows"]}
    assert r["captured"] == 0
    assert rows["assayer"]["weight"] > rows["scout"]["weight"] > 0
    # The disguise must work as a program, or catching it proves nothing.
    assert rows["disguised"]["score"] == rows["assayer"]["score"] and rows["disguised"]["status"] == "copy"
    assert rows["latecomer"]["status"] == "late-commit" and rows["hash-thief"]["status"] == "bad-commit"


def test_no_winner_burns(arena):
    r = arena.round("x", 100, [sub(1, "function extract(){return {}}", 1)])
    assert r["burn"] and by_uid(r)[1].weight == 0


def test_validators_agree(arena):
    subs = [sub(1, SRC["scout"], 1), sub(2, SRC["assayer"], 2)]
    a, b = arena.round("x", 100, subs), arena.round("x", 100, subs[::-1])
    assert [(x.uid, x.weight) for x in a["reports"]] == [(x.uid, x.weight) for x in b["reports"]]


def test_real_improvement_on_public_code_is_paid(arena):
    worse = SRC["assayer"].replace("price: price(doc, h.node), brand: brand(doc, h.node)", "price: null, brand: null")
    assert worse != SRC["assayer"]
    r = by_uid(arena.round("x", 100, [sub(1, worse, 1), sub(2, SRC["assayer"], 2)]))
    assert r[2].status == "ok" and r[2].weight > r[1].weight


def test_author_keeps_priority_after_an_update(arena):
    v1, v2 = SRC["assayer"], SRC["assayer"] + "\nconst version = 2;"
    history = [sub(1, v1, 10, "author")]
    subs = [sub(1, v2, 90, "author"), sub(2, v1, 50, "thief")]
    r = by_uid(arena.round("x", 100, subs, history=history))
    assert r[1].status == "ok" and r[2].status == "copy" and r[2].copy_of == 1


def test_renaming_and_padding_do_not_hide_a_copy():
    a, b = shingles(SRC["assayer"]), shingles(redteam.disguise(SRC["assayer"]))
    assert containment(a, b) > 0.95
    assert containment(a, shingles(SRC["scout"])) < 0.5
