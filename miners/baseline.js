// The floor. A miner has to beat this before it earns anything.
function extract(doc) {
  const h1 = doc.first('h1');
  if (doc.kind === 'article') return { headline: h1 ? h1.text : doc.title };
  const m = doc.nodes.map(n => n.own).join(' \n ').match(/(?:[$€£]|USD|EUR)\s?\d[\d.,]*/);
  return { name: h1 ? h1.text : doc.title, price: m ? m[0] : null };
}
