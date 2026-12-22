"""A second, unrelated subnet on the same kit: miners compete to normalise messy dates.

Run it:  python examples/dates_subnet.py
Nothing in quarry.kit or quarry.redteam changes. Only the Task below is new.
"""
import datetime as dt
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from quarry.kit import Arena, Submission, fingerprint  # noqa: E402

FORMATS = ["%d %B %Y", "%B %d, %Y", "%Y/%m/%d", "%d.%m.%Y", "%a %d %b %Y", "%b %d %Y", "%Y%m%d"]


class DateTask:
    baseline = "function extract(x){const m=x.text.match(/(\\d{4})\\/(\\d\\d)\\/(\\d\\d)/);return m?m.slice(1).join('-'):null}"

    def draw(self, seed):
        rng = random.Random(seed)
        out = []
        for _ in range(140):
            d = dt.date(1990, 1, 1) + dt.timedelta(days=rng.randrange(16000))
            f = rng.choice(FORMATS)
            out.append({"input": {"text": d.strftime(f)}, "want": d.isoformat(), "fmt": f})
        return out

    def grade(self, case, output):
        return {"date": 1.0 if output == case["want"] else (0.0 if output is None else -0.25)}


GOOD = """
const M='jan feb mar apr may jun jul aug sep oct nov dec'.split(' '), p=n=>String(n).padStart(2,'0');
function extract(x){const t=x.text.toLowerCase();let m;
  if(m=t.match(/^(\\d{4})\\/?(\\d\\d)\\/?(\\d\\d)$/))return m[1]+'-'+m[2]+'-'+m[3];
  if(m=t.match(/^(\\d\\d)\\.(\\d\\d)\\.(\\d{4})$/))return m[3]+'-'+m[2]+'-'+m[1];
  const mo=M.findIndex(k=>t.includes(k)), y=t.match(/\\d{4}/), d=t.replace(/\\d{4}/,'').match(/\\d{1,2}/);
  return mo>=0&&y&&d?y[0]+'-'+p(mo+1)+'-'+p(d[0]):null}
"""


def main():
    subs = [Submission(1, GOOD, fingerprint(GOOD, "a"), 10, "a", "honest"),
            Submission(2, GOOD, fingerprint(GOOD, "b"), 20, "b", "copycat")]
    r = Arena(DateTask()).round("demo-seed", 100, subs)
    for x in r["reports"]:
        print(f"{x.label:9} score {x.score:.2f}  weight {x.weight:.2f}  {x.status} {x.reason}")
    return r


if __name__ == "__main__":
    main()
