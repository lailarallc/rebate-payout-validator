// What a link to this page can carry: the filters, the record that is open, and nothing else.
// The main page and the one-page summary read the same settings and apply the same filter, so a
// link opens on the same decisions wherever it lands.
export const DEFAULT = { program: 'all', direction: 'all', rule: 'all', counted: [], multi: false, search: '', record: '' };

export const PROGRAMS = { all: 'Both programs', c: 'Contractor install bonus', s: 'Distributor volume rebate' };
export const DIRECTIONS = { all: 'Over- and underpaid', over: 'Overpaid', under: 'Underpaid' };

const KEYS = ['program', 'direction', 'rule', 'counted', 'multi', 'search', 'record'];

export function isDefault(view) {
	return toQuery({ ...view, record: '' }) === '';
}

export function toQuery(view) {
	const q = new URLSearchParams();
	if (view.program !== 'all') q.set('program', view.program);
	if (view.direction !== 'all') q.set('direction', view.direction);
	if (view.rule !== 'all') q.set('rule', view.rule);
	if (view.counted.length) q.set('counted', view.counted.join('.'));
	if (view.multi) q.set('multi', '1');
	if (view.search.trim()) q.set('search', view.search.trim());
	if (view.record) q.set('record', view.record);
	return q.toString();
}

/**
 * Read a link's settings. `rules` is the class numbers the page knows, as strings. Anything not
 * recognized returns the default view with known: false, so the page can say so.
 */
export function parseView(search, rules) {
	const q = new URLSearchParams(search);
	const one = (k) => q.get(k);
	const view = {
		program: one('program') ?? 'all',
		direction: one('direction') ?? 'all',
		rule: one('rule') ?? 'all',
		counted: one('counted') === null ? [] : one('counted').split('.'),
		multi: one('multi') !== null,
		search: (one('search') ?? '').slice(0, 80),
		record: one('record') ?? ''
	};
	const known =
		[...q.keys()].every((k) => KEYS.includes(k)) &&
		Object.hasOwn(PROGRAMS, view.program) &&
		Object.hasOwn(DIRECTIONS, view.direction) &&
		(view.rule === 'all' || rules.includes(view.rule)) &&
		view.counted.every((c) => rules.includes(c)) &&
		(one('multi') === null || one('multi') === '1') &&
		/^[A-Z0-9-]{0,20}$/.test(view.record);
	return known ? { view, known } : { view: { ...DEFAULT }, known };
}

/** The decisions a view shows. The open record does not change which ones they are. */
export function matches(f, view) {
	const text = view.search.trim().toLowerCase();
	return (
		(view.program === 'all' || f.t === view.program) &&
		(view.direction === 'all' || (view.direction === 'over' ? f.d > 0 : f.d < 0)) &&
		(view.rule === 'all' || f.k.includes(+view.rule)) &&
		(!view.counted.length || view.counted.includes(String(f.pk))) &&
		(!view.multi || f.k.length > 1) &&
		(text === '' || (f.id + ' ' + f.m + ' ' + f.n).toLowerCase().includes(text))
	);
}

/** The settings in words, one line each. `labels` maps a class number to its name on the page. */
export function describe(view, labels) {
	const out = [PROGRAMS[view.program], DIRECTIONS[view.direction]];
	out.push(view.rule === 'all' ? 'Any rule' : 'Breaks this rule: ' + labels[view.rule]);
	if (view.counted.length) out.push('Counted under: ' + view.counted.map((c) => labels[c]).join('; '));
	if (view.multi) out.push('Breaks more than one rule');
	if (view.search.trim()) out.push('Member or record contains “' + view.search.trim() + '”');
	return out;
}
