# Writing a document family

A family is one kind of document (invoice, lab report, lease ...). It has three parts: field specs, a record sampler,
and layouts ("skins") that render a record as text. `invoice.py`, `lab_report.py` and `lease.py` are the reference
implementations; read one fully before writing a new family.

## The contract

```python
FAMILY = Family("receipt", FIELDS, sample, train_skins=(a, b, c), eval_skins=(d, e))
```

- `FIELDS`: 12-25 `FieldSpec(key, type, names, descriptions, options=())`. Types: `string`, `date`, `number`,
  `integer`, `enum`. `names` are 2-3 snake_case keys a request may use (unique across the whole family);
  `descriptions` say precisely what the field is, so a careful reader never has two defensible answers. Enum options
  are lowercase snake_case.
- `sample(rng) -> Record`: draws one realistic record. `Record.values` maps a field key to `Value(gold, surface)`:
  - date: `Value(d.isoformat(), V.fmt_date(d, style))`
  - number: `Value(float, text)`, e.g. `Value(1234.5, V.money_text(1234.5, country, style))`
  - integer: `Value(int, text)`; enum: `Value(option, phrase that states it)`; string: the text as written.
  Fields a document does not state are simply left out of `values`. `Record.context` holds everything else the skins
  need (line items, decoy values, people who are not fields...).
- Skins are `skin(record, rng) -> str`. Three train skins and two eval skins, each a different document layout.

## Rules (the generator and `check_family` enforce most of them)

1. **Every stated value goes through `r.m(key)`.** It marks where the document states the field; the scorer only
   accepts evidence that covers a marked place. Never write a record value into the text unmarked (not in a header,
   not in a sentence), and never uppercase or edit a marked value (use `render.upper_unmarked`).
2. **Every skin states every field in `record.values`.** The generator raises if a skin leaves one out. A field the
   layout cannot show must be left out of the record by the sampler instead.
3. **An absent field must not be inferable from stated ones.** Fields that determine each other are present together
   or absent together (lease end date with term length; invoice due date with payment terms).
4. **Decoys are good, ambiguity is not.** Add unmarked values of the same type with clearly different labels: previous
   results, ship-to addresses, order dates, reference numbers, reference ranges. Two fields must never be
   indistinguishable for a careful human reader.
5. **Train and eval layouts differ in structure**, not just labels (table vs prose vs export vs two-column scan). Each
   skin keeps its own boilerplate text: do not share sentences between a train skin and an eval skin, or the eval
   rows become near-duplicates of training rows.
6. **Realism.** Use `values.py` (countries, names, companies, addresses, phones, `money_text`, `fmt_date`, `ident`)
   and `render.py` (`kv_lines`, `table`, `two_columns`, `pick`). Labels and formats follow the document's country.
   Typical length 800-3,000 characters; some documents long, with boilerplate around the fields.
7. **Determinism.** Use only the `rng` you are given: no `random` module functions, no `set` iteration, no clock.
8. **Only your own file.** Do not change `core.py`, `values.py`, `render.py`, `generate.py` or other families. If you
   need a helper, put it in your module.

## Check it

```bash
python -m groundex.check_family groundex.families.<name> --show   # invariants + one sample per layout
python -m pytest -q tests
```

Read the printed samples as a reviewer would: is each document plausible, is every gold answer the only defensible
answer, is evidence the line that states the value?
