export const meta = {
  name: 'public-docs-judge',
  description: 'Two judges rate every field of two anonymised extraction replies on 14 new public documents (blind)',
  phases: [{ title: 'Judge', detail: '7 documents per judge, every field of both replies' }],
}

const SCHEMA = {
  type: 'object',
  properties: {
    verdicts: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          doc: { type: 'string' },
          field: { type: 'string' },
          reply: { type: 'string', enum: ['reply 1', 'reply 2'] },
          verdict: { type: 'string', enum: ['correct', 'correct_null', 'wrong_value', 'answered_not_stated', 'missed', 'quote_not_in_document'] },
          reason: { type: 'string' },
        },
        required: ['doc', 'field', 'reply', 'verdict', 'reason'],
      },
    },
  },
  required: ['verdicts'],
}

const prompt = (docs) => `You judge two document-extraction replies field by field. Read the JSONL file <project>/work/runs/20261207-public-docs/judge-input.jsonl and judge only these documents: ${docs.join(', ')}. Each line has "doc", "kind", "document" (the text), "fields" (name, type, description, options for enums) and two replies, "reply 1" and "reply 2", each the text of a JSON object whose keys are the field names; a field's entry is {"value", "evidence"} or null.

For every listed document, every field, and each of the two replies, give exactly one verdict:
- "correct": the document states this field and the reply's value is what it states (formats normalised: dates as YYYY-MM-DD, numbers without currency symbols or separators, enums as one of the options), and the evidence is copied from the document (ignore differences in whitespace only) and supports the value;
- "correct_null": the document does not state this field and the reply gives null;
- "wrong_value": the document states this field and the reply's value is different (a value for the wrong period, column, party or the like counts here);
- "answered_not_stated": the document does not state this field but the reply gives a value;
- "missed": the document states this field but the reply gives null;
- "quote_not_in_document": the value is right but the evidence is not copied from the document (beyond whitespace), or is missing.
Read the field's description carefully: it says what to extract and what not to confuse it with. Decide from the document text alone. Judge the two replies independently; you do not know which system wrote which. Give a one-line "reason" for every verdict, quoting a few words of the document where useful. Return one verdict per (document, field, reply): 2 per field. Read only that file; write nothing.`

phase('Judge')
const [a, b] = await parallel([
  () => agent(prompt(['pub-00', 'pub-02', 'pub-03', 'pub-04', 'pub-05', 'pub-06', 'pub-07']), { label: 'judge-a', phase: 'Judge', schema: SCHEMA }),
  () => agent(prompt(['pub-08', 'pub-09', 'pub-10', 'pub-11', 'pub-12', 'pub-13', 'pub-15']), { label: 'judge-b', phase: 'Judge', schema: SCHEMA }),
])
const verdicts = [...(a ? a.verdicts : []), ...(b ? b.verdicts : [])]
log(`verdicts: ${verdicts.length}`)
return { verdicts }
