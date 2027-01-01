// A copied link must open on the same settings and the same decisions. Node built-ins only.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { DEFAULT, describe, isDefault, matches, parseView, toQuery } from '../web/src/lib/view.js';

const read = (p) => JSON.parse(fs.readFileSync(new URL(p, import.meta.url), 'utf8'));
const S = read('../web/src/lib/data/summary.json');
const flagged = read('../web/static/data/flagged.json');
const rules = S.classes.map((c) => String(c.class));
const ids = (view) => flagged.filter((f) => matches(f, view)).map((f) => f.id);

test('a link round trip gives the same settings and the same decisions', () => {
	for (const change of [
		{},
		{ program: 's' },
		{ direction: 'under', rule: '8' },
		{ counted: ['1', '2', '3'], direction: 'over' },
		{ multi: true },
		{ search: 'Heating & Air', program: 'c' },
		{ record: flagged[0].id }
	]) {
		const view = { ...DEFAULT, ...change };
		const back = parseView('?' + toQuery(view), rules);
		assert.equal(back.known, true, JSON.stringify(change));
		assert.deepEqual(back.view, view);
		assert.deepEqual(ids(back.view), ids(view));
	}
});

test('the default view has no settings in its address and shows every wrong decision', () => {
	assert.equal(toQuery(DEFAULT), '');
	assert.equal(isDefault(DEFAULT), true);
	assert.equal(isDefault({ ...DEFAULT, record: 'A000001' }), true);
	assert.equal(ids(DEFAULT).length, S.verdict.flagged_records);
});

test('an unknown or old setting gives the default view and says so', () => {
	for (const q of ['?program=z', '?rule=99', '?counted=1.99', '?direction=up', '?multi=yes', '?sort=paid', '?program=constructor', '?record=<b>'])
		assert.deepEqual(parseView(q, rules), { view: { ...DEFAULT }, known: false }, q);
});

test('filtered decisions add up to the figures the page already publishes', () => {
	for (const c of S.classes) {
		const rows = flagged.filter((f) => matches(f, { ...DEFAULT, counted: [String(c.class)] }));
		assert.equal(rows.length, c.primary_count, c.label);
		assert.equal(rows.reduce((s, f) => s + Math.max(f.d, 0), 0), c.over_cents, c.label);
		assert.equal(rows.reduce((s, f) => s + Math.max(-f.d, 0), 0), c.under_cents, c.label);
	}
	assert.equal(ids({ ...DEFAULT, multi: true }).length, S.verdict.multi_defect_records);
});

test('the settings read as words', () => {
	const labels = Object.fromEntries(S.classes.map((c) => [String(c.class), c.label]));
	const text = describe({ ...DEFAULT, program: 's', counted: ['12'] }, labels).join('. ');
	assert.match(text, /Distributor volume rebate/);
	assert.ok(text.includes(labels['12']));
	assert.doesNotMatch(text, /undefined|[\u2013\u2014]/);
});
