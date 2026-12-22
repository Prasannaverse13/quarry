# Developer kit

For any subnet where miners submit code. You write two functions; the kit supplies the rest.

```bash
python -m quarry new my-subnet
python my-subnet/task.py
```

```python
class Task:
    baseline = "function extract(x) { return null }"          # must be beaten to earn
    def draw(self, seed): ...      # -> [{"input": ..., ...}], derived only from seed
    def grade(self, case, output): ...   # -> {"cell": credit}; 1 right, 0 blank, <0 wrong
```

| Piece | Use |
| --- | --- |
| `sandbox.run(source, payload)` | Run untrusted JavaScript with fuel, memory and output limits |
| `Arena(task).round(seed, block, submissions)` | Commit checks, scoring, copy detection, weights |
| `redteam.run(arena, honest, seed)` | Attack your scoring; `captured` is the share attackers earned |
| `Miner`, `Validator` | Serve code after the deadline; collect, score, set weights |
| `LocalChain` | File-backed chain for testing whole rounds without TAO |

`examples/dates_subnet.py` is a second subnet on the same kit. In CI, `python -m quarry attack` fails the build if a cheater gets paid.
