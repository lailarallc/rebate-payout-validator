<script>
	// Every number on this page is computed from the build artifact (summary.json /
	// flagged.json). None is typed by hand.
	import S from '$lib/data/summary.json';
	import { onMount, tick } from 'svelte';
	import { replaceState } from '$app/navigation';
	import { matches, parseView, toQuery } from '$lib/view.js';

	const v = S.verdict;
	const cls = S.classes;
	const byClass = Object.fromEntries(cls.map((c) => [c.class, c]));

	// ---------------------------------------------------------------- formatting
	const nf = new Intl.NumberFormat('en-US');
	const dollars = (c) => '$' + nf.format(Math.round(Math.abs(c) / 100));
	const cents = (c) =>
		(c < 0 ? '−' : '') +
		'$' +
		new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(Math.abs(c) / 100);
	const signed = (c) => (c > 0 ? '+' : c < 0 ? '−' : '') + cents(Math.abs(c)).replace('−', '');
	const millions = (c) => (c >= 1e8 ? '$' + (c / 1e8).toFixed(2) + ' million' : dollars(c));
	const pct = (a, b) => ((100 * a) / b).toFixed(1) + '%';
	const count = (n) => nf.format(n);
	const decisions = (n) => count(n) + (n === 1 ? ' decision' : ' decisions');

	// rule number -> rulebook anchor
	const SECTION = {
		A1: 'a1-who-can-earn', A2: 'a2-what-earns-and-how-much', A3: 'a3-when-the-install-must-happen',
		A4: 'a4-when-the-claim-must-be-filed', A5: 'a5-what-documentation-is-required',
		A6: 'a6-one-bonus-per-unit', A7: 'a7-substitutions', A8: 'a8-reduced-payment-for-late-documentation',
		A9: 'a9-paying-earned-bonuses', B1: 'b1-who-can-earn', B3: 'b3-qualifying-volume', B4: 'b4-tiers-and-rates',
		B5: 'b5-growth-bonus', B6: 'b6-payment'
	};
	const ruleHref = (rule) => '/rules#' + (SECTION[rule.slice(0, 2)] ?? '');

	// ---------------------------------------------------------------- verdict charts
	// Classes under the display floor, grouped by program (install bonus vs rebate statement).
	const OTHER_LABEL = { spiff: 'Other install-bonus rules', tier: 'Other rebate-statement rules', both: 'Rules that cover both programs' };
	function otherGroups(list) {
		return ['spiff', 'tier', 'both']
			.map((f) => ({ f, list: list.filter((c) => c.family === f) }))
			.filter((g) => g.list.length)
			.map((g) => ({ ...g, label: OTHER_LABEL[g.f] + ' (fewer than ' + S.min_display + ' decisions each)', rules: [...new Set(g.list.map((c) => c.rule))].join(', ') }));
	}

	// Each bar carries the classes behind it, so its number can be opened as rows in the table.
	function breakdown(side) {
		const field = side + '_cents';
		const n = side + '_count';
		const shown = cls.filter((c) => c.shown && c[field] > 0);
		const rows = shown.map((c) => ({ label: c.label, rule: c.rule, value: c[field], n: c[n], classes: [c.class] }));
		// Thin classes are grouped, but by program, so the rebate program keeps a named bar.
		for (const g of otherGroups(cls.filter((c) => !c.shown && c[field] > 0)))
			rows.push({ label: g.label, rule: g.rules, value: g.list.reduce((s, c) => s + c[field], 0), n: g.list.reduce((s, c) => s + c[n], 0), classes: g.list.map((c) => c.class) });
		rows.sort((a, b) => b.value - a.value);
		const max = Math.max(...rows.map((r) => r.value));
		return rows.map((r) => ({ ...r, w: (100 * r.value) / max }));
	}
	const charts = [
		{ side: 'over', title: 'Where the Overpayment Came From', rows: breakdown('over'), total: v.over_cents },
		{ side: 'under', title: 'Where the Underpayment Came From', rows: breakdown('under'), total: v.under_cents }
	];

	const fam = S.families;
	const rebateShare = pct(fam.tier.paid_cents, v.approved_cents);
	const kindsFound = cls.filter((c) => c.present_count > 0).length;

	// ---------------------------------------------------------------- program view
	const groups = [
		{ key: 'submitted', title: 'Submitted by Members, Approved by Galewick', note: 'The claim itself broke a rule, and Galewick paid it anyway.' },
		{ key: 'calculated', title: 'Calculated by Galewick', note: "The member did nothing wrong. Galewick's own arithmetic or decision was off." }
	].map((g) => {
		const rows = cls.filter((c) => c.origin === g.key);
		return {
			...g,
			rows: rows.filter((c) => c.shown).sort((a, b) => b.over_cents + b.under_cents - (a.over_cents + a.under_cents)),
			// A rule no decision broke is not listed as broken.
			other: otherGroups(rows.filter((c) => !c.shown && c.present_count > 0)),
			classes: rows.map((c) => c.class),
			over: rows.reduce((s, c) => s + c.over_cents, 0),
			under: rows.reduce((s, c) => s + c.under_cents, 0),
			records: rows.reduce((s, c) => s + c.primary_count, 0)
		};
	});
	const sub = groups[0];
	const calc = groups[1];

	// ---------------------------------------------------------------- claims view
	let flagged = $state([]);
	let loaded = $state(false);
	let failed = $state(false);
	let program = $state('all');
	let direction = $state('all');
	let klass = $state('all');
	let query = $state('');
	let page = $state(0);
	let open = $state(null);
	// Set when a number on the page is opened as rows: the decisions counted under these rules
	// (first rule broken), or the decisions that break more than one rule.
	let only = $state(null);
	// A phone stacks each row as a block, so it shows fewer per page to keep the page short.
	let PAGE = $state(25);

	// The rule trail: one line per rule checked, in the rulebook's order.
	const STEPS = S.trail_steps;
	const STATUS = { p: 'Pass', f: 'Fail', n: 'Does not apply', r: 'Result' };
	const MARK = { p: '✓', f: '✕', n: '–', r: '=' };

	onMount(async () => {
		if (window.matchMedia('(max-width: 640px)').matches) PAGE = 10;
		const link = parseView(location.search, cls.map((c) => String(c.class)));
		apply(link.view);
		unknownLink = !link.known;
		written = link.known ? toQuery(link.view) : '';
		linkRead = true;
		try {
			const r = await fetch('/data/flagged.json');
			flagged = await r.json();
			loaded = true;
		} catch (e) {
			failed = true;
			return;
		}
		// A link to one record opens the page of the table that holds it.
		if (link.view.record) {
			const at = sorted.findIndex((f) => f.id === link.view.record);
			if (at < 0) {
				apply(parseView('', []).view);
				written = '';
				unknownLink = true;
			} else {
				page = Math.floor(at / PAGE);
				open = link.view.record;
			}
		}
	});

	// ---------------------------------------------------------------- the settings, in the address
	let unknownLink = $state(false);
	let linkRead = $state(false);
	let copied = $state('');
	let written = '';
	const view = $derived({
		program,
		direction,
		rule: klass,
		counted: only?.classes ? only.classes.map(String) : [],
		multi: Boolean(only?.multi),
		search: query,
		record: open ?? ''
	});

	const summaryHref = $derived.by(() => {
		const q = toQuery({ ...view, record: '' });
		return '/summary' + (q ? '?' + q : '');
	});

	function apply(v) {
		program = v.program;
		direction = v.direction;
		klass = v.rule;
		query = v.search;
		only = v.counted.length || v.multi ? { classes: v.counted.length ? v.counted.map(Number) : undefined, multi: v.multi, label: onlyLabel(v) } : null;
		open = null;
	}
	function onlyLabel(v) {
		if (v.multi) return 'decisions that break more than one rule';
		const same = (list) => list.length === v.counted.length && list.every((c) => v.counted.includes(String(c)));
		const group = groups.find((g) => same(g.classes));
		if (group) return startedWith(group);
		const bar = [...charts.flatMap((ch) => ch.rows), ...groups.flatMap((g) => g.other.map((o) => ({ label: o.label, classes: o.list.map((c) => c.class) })))].find((r) => same(r.classes));
		return 'decisions counted under ' + (bar?.label ?? v.counted.map((c) => byClass[c].label).join('; '));
	}
	const startedWith = (g) => 'decisions that started with what ' + (g.key === 'submitted' ? 'a member submitted' : 'Galewick calculated');

	$effect(() => {
		const q = toQuery(view);
		if (!linkRead || q === written || (!loaded && !failed)) return;
		written = q;
		copied = '';
		unknownLink = false;
		replaceState(location.pathname + (q ? '?' + q : '') + location.hash, {});
	});

	async function copyLink() {
		const q = toQuery(view);
		try {
			await navigator.clipboard.writeText(location.origin + location.pathname + (q ? '?' + q : '') + '#claims-title');
			copied = 'Link copied.';
		} catch {
			copied = 'Copy failed. The link in the address bar opens this view.';
		}
	}

	const filtered = $derived(flagged.filter((f) => matches(f, view)));
	const sorted = $derived([...filtered].sort((a, b) => Math.abs(b.d) - Math.abs(a.d)));
	const pages = $derived(Math.max(1, Math.ceil(sorted.length / PAGE)));
	const rows = $derived(sorted.slice(page * PAGE, page * PAGE + PAGE));
	const fOver = $derived(filtered.filter((f) => f.d > 0).reduce((s, f) => s + f.d, 0));
	const fUnder = $derived(-filtered.filter((f) => f.d < 0).reduce((s, f) => s + f.d, 0));

	function resetPage() {
		page = 0;
		open = null;
	}

	// Open the rows behind a number: set the filters to exactly the decisions it counts.
	async function show(preset = {}) {
		program = preset.program ?? 'all';
		direction = preset.direction ?? 'all';
		klass = 'all';
		query = '';
		only = preset.classes || preset.multi ? { classes: preset.classes, multi: preset.multi, label: preset.label } : null;
		resetPage();
		await tick();
		const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
		const title = document.getElementById('claims-title');
		title?.scrollIntoView({ behavior: calm ? 'auto' : 'smooth', block: 'start' });
		title?.focus({ preventScroll: true });
	}
</script>

<svelte:head>
	<title>Payout Math | Lailara LLC</title>
	<link rel="canonical" href="https://payoutmath.lailarallc.com/" />
</svelte:head>

<div class="lailara-container">
<!-- ============================================================ VERDICT -->
<section class="view" id="verdict" aria-labelledby="verdict-title">
	<div class="ll-column">
		<p class="eyebrow">Payout Math · Galewick Climate Systems · {S.params.program_year} program year</p>
		<h1 id="verdict-title" class="verdict">
			<span class="ll-headline-number">{dollars(v.over_cents)}</span>
			<span class="verdict-line">of {millions(v.approved_cents)} approved for payout should never have been approved.</span>
		</h1>
		<p class="source">
			<span class="tag">Counted</span>
			<button class="src" onclick={() => show({ direction: 'over' })}>See every overpaid decision</button>
		</p>
		<p class="second">
			<span class="ll-headline-number">{dollars(v.under_cents)}</span>
			<span class="verdict-line">was earned under Galewick's own rules and never paid.</span>
		</p>
		<p class="source">
			<span class="tag">Counted</span>
			<button class="src" onclick={() => show({ direction: 'under' })}>See every underpaid decision</button>
		</p>
		<p class="lede">
			I worked out what each of Galewick's {count(S.universe.claims)} install-bonus claims and
			{count(S.universe.statements)} distributor rebate statements earned, starting from the
			<a href="/rules">published program rules</a> and not from what was paid. That is what re-derived means
			here. {count(v.flagged_records)} payout decisions came out wrong: {count(fam.spiff.flagged_records)} on
			install-bonus claims and {count(fam.tier.flagged_records)} on rebate statements.
		</p>
		<p class="lede">
			Pick any of the {count(v.flagged_records)} in <a href="#claims">the table below</a> to see every rule it was
			checked against, in order, and the one that decided it. Galewick Climate Systems is an invented HVAC
			manufacturer, and its figures are a synthetic dataset.
		</p>
	</div>

	<div class="stats">
		<div class="stat">
			<span class="ll-benchmark-value">{count(v.flagged_records)}</span>
			<span class="stat-label">payout decisions that break a rule</span>
			<button class="src" onclick={() => show()}>See all {count(v.flagged_records)}</button>
		</div>
		<div class="stat">
			<span class="ll-benchmark-value">{count(v.multi_defect_records)}</span>
			<span class="stat-label">of them break more than one: a claim for a substituted model also mismatches its invoice (A5.2)</span>
			<button class="src" onclick={() => show({ multi: true, label: 'decisions that break more than one rule' })}>See these {count(v.multi_defect_records)}</button>
		</div>
		<div class="stat">
			<span class="ll-benchmark-value">{rebateShare}</span>
			<span class="stat-label">of dollars paid went to distributor rebates, where {count(fam.tier.flagged_records)} of {count(S.universe.statements)} statements were wrong</span>
			<button class="src" onclick={() => show({ program: 's' })}>See these {count(fam.tier.flagged_records)}</button>
		</div>
	</div>
	<p class="footnote plain">
		Every figure on this page is counted from Galewick's claims and statements. None is estimated, so none carries a
		range. Overpayments and underpayments are counted separately and never netted: a contractor who was underpaid
		is not made whole by another contractor's overpayment.
	</p>

	<div class="charts">
		{#each charts as ch}
			<figure class="chart">
				<figcaption class="chart-title">{ch.title}</figcaption>
				<p class="chart-sub">{dollars(ch.total)} {ch.side === 'over' ? 'overpaid' : 'underpaid'}, by the rule each decision broke first</p>
				<ol class="bars">
					{#each ch.rows as r}
						<li>
							<div class="bar-label"><span>{r.label}</span> {#if r.classes.length === 1}<a class="rule" href={ruleHref(r.rule)}>{r.rule}</a>{:else}<span class="muted">{r.rule}</span>{/if}</div>
							<svg class="bar" viewBox="0 0 100 14" preserveAspectRatio="none" aria-hidden="true">
								<rect x="0" y="0" width={Math.max(r.w, 0.6)} height="14" />
							</svg>
							<div class="bar-value">
								{dollars(r.value)} <span class="muted">· {decisions(r.n)}</span>
								<button class="src" onclick={() => show({ direction: ch.side, classes: r.classes, label: 'decisions counted under ' + r.label })} aria-label={'See the ' + decisions(r.n) + ' counted under ' + r.label}>See the rows</button>
							</div>
						</li>
					{/each}
				</ol>
			</figure>
		{/each}
	</div>
	<p class="footnote">
		A decision that breaks several rules is counted once, under the first rule it breaks in a fixed order:
		eligibility, then evidence, then arithmetic. Bars sum to the totals above. Rules with fewer than
		{S.min_display} decisions are grouped, by program, as “Other”. Records as of {S.universe.as_of}; {count(S.universe.in_process_claims)}
		claims still inside the {S.params.claim_processing_days}-day processing window are not counted. Received dates are
		business-day intake dates: a claim submitted on a weekend counts as received the next business day.
	</p>
</section>

<!-- ============================================================ CLAIMS -->
<section class="view" id="claims" aria-labelledby="claims-title">
	<div class="ll-column">
		<h2 id="claims-title" class="ll-section-title" tabindex="-1">All {count(v.flagged_records)} Wrong Decisions, Rule by Rule</h2>
		<p class="body">
			Each line is one payout decision that breaks a rule, with what was paid and what was earned. Underpayments sit
			in the same table with the opposite sign. Select a record number to open its rule trail: every rule the
			decision was checked against, in the order the <a href="/rules">rulebook</a> sets, with the facts from the
			record. The first rule that fails is the one the dollars are counted under.
		</p>
	</div>

	<div class="filters" role="group" aria-label="Filter the decisions">
		<label>Program
			<select bind:value={program} onchange={resetPage}>
				<option value="all">Both programs</option>
				<option value="c">Contractor install bonus</option>
				<option value="s">Distributor volume rebate</option>
			</select>
		</label>
		<label>Direction
			<select bind:value={direction} onchange={resetPage}>
				<option value="all">Over- and underpaid</option>
				<option value="over">Overpaid</option>
				<option value="under">Underpaid</option>
			</select>
		</label>
		<label>Rule broken
			<select bind:value={klass} onchange={resetPage}>
				<option value="all">Any rule</option>
				{#each cls.filter((c) => c.present_count > 0) as c}
					<option value={String(c.class)}>{c.rule} · {c.label}</option>
				{/each}
			</select>
		</label>
		<label class="search">Member or record
			<input type="search" bind:value={query} oninput={resetPage} placeholder="e.g. A001234 or Supply" />
		</label>
	</div>

	<p class="link-row">
		<button class="copy" onclick={copyLink}>Copy link to this view</button>
		<a href={summaryHref}>Print this view on one page</a>
		<span role="status">{copied}</span>
	</p>
	{#if unknownLink}
		<p class="body" role="status">The link had a setting this page does not recognize, so every decision is shown.</p>
	{/if}

	{#if failed}
		<p class="body">The list of decisions could not be loaded. Reload the page to try again.</p>
	{:else if !loaded}
		<p class="body muted">Loading {count(v.flagged_records)} records…</p>
	{:else}
		{#if only}
			<p class="showing">
				Showing only the {only.label}.
				<button class="src" onclick={() => show()}>Show all {count(v.flagged_records)}</button>
			</p>
		{/if}
		<p class="result-line" aria-live="polite">
			{decisions(filtered.length)} ·
			<span class="over">{dollars(fOver)} overpaid</span> ·
			<span class="under">{dollars(fUnder)} underpaid</span>
		</p>
		<div class="table-wrap">
			<!-- svelte-ignore a11y_no_redundant_roles (display:block on phones strips implicit table roles) -->
			<table class="claims" role="table">
				<thead role="rowgroup">
					<tr role="row">
						<th scope="col" role="columnheader">Record</th>
						<th scope="col" role="columnheader">Member</th>
						<th scope="col" role="columnheader">First rule broken</th>
						<th scope="col" role="columnheader" class="num">Paid</th>
						<th scope="col" role="columnheader" class="num">Earned</th>
						<th scope="col" role="columnheader" class="num">Difference</th>
					</tr>
				</thead>
				<tbody role="rowgroup">
					{#each rows as f (f.id)}
						{@const c = byClass[f.pk]}
						{@const firstFail = f.tr.findIndex((s) => s[1] === 'f')}
						<tr class="row" role="row" class:open={open === f.id}>
							<td role="cell"><button class="rec" aria-expanded={open === f.id} onclick={() => (open = open === f.id ? null : f.id)}>{f.id}</button></td>
							<td role="cell" data-label="Member"><span class="member">{f.n}</span> <span class="muted">{f.m}</span></td>
							<td role="cell" data-label="First rule broken">
								<a class="rule" href={ruleHref(c.rule)}>{c.rule}</a> {c.label}
								{#if f.k.length > 1}<span class="more">+{f.k.length - 1} more</span>{/if}
							</td>
							<td class="num" role="cell" data-label="Paid">{cents(f.p)}</td>
							<td class="num" role="cell" data-label="Earned">{cents(f.e)}</td>
							<td class="num" role="cell" data-label="Difference" class:over={f.d > 0} class:under={f.d < 0}>{signed(f.d)} <span class="dir">{f.d > 0 ? 'overpaid' : 'underpaid'}</span></td>
						</tr>
						{#if open === f.id}
							<tr class="trail-row" role="row">
								<td colspan="6" role="cell">
									<p class="trail-title">Rule trail for {f.id}</p>
									<ol class="trail">
										{#each f.tr as s, i}
											<li class={'t-' + s[1]}>
												<span class="t-status"><span aria-hidden="true">{MARK[s[1]]}</span> {STATUS[s[1]]}</span>
												<span class="t-body">
													<a class="rule" href={ruleHref(s[0])}>{s[0]}</a>
													<strong>{STEPS[f.t][i]}.</strong>
													{s[2]}.
													{#if i === firstFail}<span class="t-first">First rule broken: the {cents(Math.abs(f.d))} {f.d > 0 ? 'overpaid' : 'underpaid'} is counted here.</span>{/if}
												</span>
											</li>
										{/each}
									</ol>
								</td>
							</tr>
						{/if}
					{/each}
				</tbody>
			</table>
		</div>
		<div class="pager">
			<button onclick={() => { page = Math.max(0, page - 1); open = null; }} disabled={page === 0}>Previous</button>
			<span>Page {page + 1} of {pages}</span>
			<button onclick={() => { page = Math.min(pages - 1, page + 1); open = null; }} disabled={page >= pages - 1}>Next</button>
		</div>
		<p class="footnote">
			Sorted by size of the difference. “Does not apply” means the rule had nothing to test on that record: a claim
			with no substituted model, for example. The “Rule broken” filter finds a rule anywhere in a trail, so a decision
			that breaks two rules appears under both.
		</p>
	{/if}
</section>

<!-- ============================================================ PROGRAM -->
<section class="view" id="program" aria-labelledby="program-title">
	<div class="ll-column">
		<h2 id="program-title" class="ll-section-title">More Decisions Start With Members, More Dollars With Galewick</h2>
		<p class="body">
			{pct(sub.records, v.flagged_records)} of wrong decisions started with something a member submitted. They
			account for {dollars(sub.over + sub.under)} of the {dollars(v.over_cents + v.under_cents)} paid wrongly in
			either direction. The other {dollars(calc.over + calc.under)}, or {pct(calc.over + calc.under, v.over_cents + v.under_cents)},
			came from Galewick's own calculations. A member-submitted error averaged {dollars((sub.over + sub.under) / sub.records)}.
			A Galewick calculation error averaged {dollars((calc.over + calc.under) / calc.records)}, and
			{dollars(fam.tier.over_cents + fam.tier.under_cents)} of the total sits on {count(fam.tier.flagged_records)} distributor
			rebate statements.
		</p>
	</div>

	{#each groups as g}
		<h3 class="group-title">{g.title}</h3>
		<p class="group-note">
			{g.note} {decisions(g.records)} · {dollars(g.over)} overpaid · {dollars(g.under)} underpaid.
			<button class="src" onclick={() => show({ classes: g.classes, label: startedWith(g) })}>See the rows</button>
		</p>
		<div class="table-wrap">
			<!-- svelte-ignore a11y_no_redundant_roles (display:block on phones strips implicit table roles) -->
			<table class="program" role="table">
				<thead role="rowgroup">
					<tr role="row">
						<th scope="col" role="columnheader">Rule</th>
						<th scope="col" role="columnheader">What went wrong</th>
						<th scope="col" role="columnheader" class="num">Decisions (first rule broken)</th>
						<th scope="col" role="columnheader" class="num">Decisions (rule broken at all)</th>
						<th scope="col" role="columnheader" class="num">Overpaid</th>
						<th scope="col" role="columnheader" class="num">Underpaid</th>
					</tr>
				</thead>
				<tbody role="rowgroup">
					{#each g.rows as c}
						<tr role="row">
							<td role="cell"><a class="rule" href={ruleHref(c.rule)}>{c.rule}</a></td>
							<td role="cell" data-label="What went wrong">{c.label}</td>
							<td class="num" role="cell" data-label="Decisions (first rule broken)"><button class="src num-src" onclick={() => show({ classes: [c.class], label: 'decisions counted under ' + c.label })} aria-label={'See the ' + decisions(c.primary_count) + ' counted under ' + c.label}>{count(c.primary_count)}</button></td>
							<td class="num" role="cell" data-label="Decisions (rule broken at all)">{count(c.present_count)}</td>
							<td class="num" role="cell" data-label="Overpaid">{dollars(c.over_cents)}</td>
							<td class="num" role="cell" data-label="Underpaid">{dollars(c.under_cents)}</td>
						</tr>
					{/each}
					{#each g.other as o}
						<tr class="other" role="row">
							<td role="cell">{o.rules}</td>
							<td role="cell" data-label="What went wrong">{o.label}</td>
							<td class="num" role="cell" data-label="Decisions (first rule broken)"><button class="src num-src" onclick={() => show({ classes: o.list.map((c) => c.class), label: 'decisions counted under ' + o.label })} aria-label={'See the decisions counted under ' + o.label}>{count(o.list.reduce((s, c) => s + c.primary_count, 0))}</button></td>
							<td class="num" role="cell" data-label="Decisions (rule broken at all)">{count(o.list.reduce((s, c) => s + c.present_count, 0))}</td>
							<td class="num" role="cell" data-label="Overpaid">{dollars(o.list.reduce((s, c) => s + c.over_cents, 0))}</td>
							<td class="num" role="cell" data-label="Underpaid">{dollars(o.list.reduce((s, c) => s + c.under_cents, 0))}</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
	{/each}
	<p class="footnote">
		“First rule broken” counts each decision once and sums to the totals at the top of the page. Select a count to
		see its rows. “Rule broken at all” is informational: a decision that breaks two rules appears in both rows.
	</p>
</section>

<!-- ============================================================ METHOD -->
<section class="view" id="method" aria-labelledby="method-title">
	<div class="ll-column">
		<h2 id="method-title" class="ll-section-title">How I Built the Data and the Check</h2>
		<p class="body">
			Galewick's {count(S.universe.claims)} claims and {count(S.universe.statements)} rebate statements are
			generated from a fixed starting number, so the same data comes out on every run. I wrote down the rules before
			the first number was generated. Every value in the <a href="/rules">rulebook</a> was drawn at random from a
			range with a stated basis, so no figure in it was chosen by hand.
		</p>
		<p class="body">
			I planted errors of {count(kindsFound)} kinds on {count(v.flagged_records)} payout decisions. The kinds are the ones I have seen
			in over 20 years of incentive operations. How often each one occurs follows a stated scale, because no
			published source breaks claim errors down by type. Each kind is planted at its rate times the number of claims
			or statements, rounded to a whole case with at least one, so the counts repeat by design.
		</p>
		<p class="body">
			The check reads only what Galewick's systems would hold (claims, documents, invoices, credits, statements) and
			the published rules. It never sees which errors were planted. It finds all {count(v.flagged_records)} and
			flags nothing else.
		</p>
		{#each S.bounds as b}
			<p class="footnote">
				<strong>{b.result === 'PASS' ? 'Within' : 'Outside'} a published range.</strong>
				{b.what}: {(b.measured_bp / 100).toFixed(1)}%, against {b.low_bp / 100}-{b.high_bp / 100}% reported by {b.source}.
				{#if b.result !== 'PASS'}The error rates were not adjusted to close the gap.{/if}
			</p>
		{/each}
	</div>
</section>

<!-- ============================================================ CHECK -->
<section class="view" id="check" aria-labelledby="check-title">
	<div class="ll-column">
		<h2 id="check-title" class="ll-section-title">How to Check These Figures</h2>
		<ol class="steps">
			<li>
				<strong>Open one decision.</strong> Select any record number in <a href="#claims">the table</a>. Its rule
				trail lists each rule checked, and each rule number opens that rule in the rulebook.
			</li>
			<li>
				<strong>Work it out by hand.</strong> The trail gives the facts from the record: the dates, the model, the
				serial, the volume. The <a href="/rules">rulebook</a> gives the amounts and the thresholds. Your answer should
				match the Earned column to the cent.
			</li>
			<li>
				<strong>Add them up.</strong> Set Direction to Overpaid, and the line above the table reads
				{dollars(v.over_cents)}. Set it to Underpaid, and it reads {dollars(v.under_cents)}. Every other number on the
				page has a link that opens its rows the same way.
			</li>
			<li>
				<strong>Take the data.</strong> <a href="/data/flagged.json" data-sveltekit-reload>Every wrong decision with its rule trail</a>
				and the <a href="/rules/galewick-program-rules.md" data-sveltekit-reload>rulebook as plain text</a> are
				files you can download. The code, the full dataset and the tests are in the
				<a href="https://github.com/lailarallc/rebate-payout-validator" target="_blank" rel="noopener">public repository</a>.
			</li>
		</ol>
		<p class="body actions">
			<a class="button" href={summaryHref}>One-page summary to print or save as a PDF</a>
			<a href="https://lailarallc.com/work/payout-math" target="_blank" rel="noopener">Read the write-up</a>
		</p>
	</div>
</section>
</div>

<style>
	.lede a,
	.body a {
		color: var(--ll-chicago-20);
		text-underline-offset: 2px;
	}
	.lede a:hover,
	.body a:hover {
		color: var(--ll-chicago-10);
	}
	.view {
		padding: 0 0 var(--ll-section-gap);
		margin-bottom: var(--ll-section-gap);
		border-bottom: 1px solid var(--ll-london-85);
	}
	.view:last-of-type {
		border-bottom: 0;
	}
	.eyebrow {
		font-family: var(--ll-sans);
		font-size: 14px;
		font-weight: 600;
		letter-spacing: 0.04em;
		text-transform: uppercase;
		color: var(--ll-hk-25);
		margin: 0 0 12px;
	}
	.verdict,
	.second {
		margin: 0;
		font-weight: 400;
	}
	.verdict .ll-headline-number,
	.second .ll-headline-number {
		display: block;
		color: var(--ll-chicago-10);
	}
	.second {
		margin-top: 24px;
	}
	.verdict-line {
		display: block;
		font-family: var(--ll-serif);
		font-size: 28px;
		line-height: 1.25;
		font-weight: 600;
		color: var(--ll-chicago-10);
		margin-top: 4px;
	}
	.ll-section-title {
		color: var(--ll-chicago-10);
		margin: 0;
		scroll-margin-top: calc(var(--ll-nav-height) + 16px);
	}
	.ll-section-title:focus {
		outline: none;
	}
	/* "Counted" beside a headline number, and the link that opens the rows behind it. */
	.source {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 6px 12px;
		margin: 8px 0 0;
		font-size: 14px;
	}
	.tag {
		font-size: 12px;
		font-weight: 600;
		letter-spacing: 0.04em;
		text-transform: uppercase;
		color: var(--ll-hk-25);
		border: 1px solid var(--ll-hk-25);
		border-radius: var(--ll-radius);
		padding: 0 6px;
	}
	.src {
		font: inherit;
		font-size: 14px;
		font-weight: 400;
		color: var(--ll-chicago-20);
		background: none;
		border: 0;
		padding: 0;
		cursor: pointer;
		text-align: left;
		text-decoration: underline;
		text-underline-offset: 2px;
	}
	.src:hover {
		color: var(--ll-chicago-10);
	}
	.num-src {
		font-variant-numeric: tabular-nums;
	}
	.lede,
	.body {
		font-size: 17px;
		line-height: 1.6;
		color: var(--ll-london-20);
		margin: 24px 0 0;
	}
	.muted {
		color: var(--ll-london-35);
	}
	.stats {
		display: grid;
		grid-template-columns: repeat(3, 1fr);
		gap: 24px;
		margin: 40px 0 0;
		padding: 24px 0;
		border-top: 1px solid var(--ll-london-85);
		border-bottom: 1px solid var(--ll-london-85);
	}
	.stat {
		display: flex;
		flex-direction: column;
		gap: 4px;
	}
	.stat .ll-benchmark-value {
		color: var(--ll-chicago-10);
	}
	.stat .src {
		margin-top: 4px;
		align-self: flex-start;
	}
	.stat-label {
		font-size: 15px;
		line-height: 1.4;
		color: var(--ll-london-35);
	}
	.charts {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 48px;
		margin-top: 40px;
	}
	.chart {
		margin: 0;
	}
	.chart-title {
		font-family: var(--ll-serif);
		font-size: 22px;
		font-weight: 600;
		line-height: 1.3;
		color: var(--ll-chicago-10);
	}
	.chart-sub {
		font-size: 14px;
		color: var(--ll-london-35);
		margin: 4px 0 16px;
	}
	.bars {
		list-style: none;
		margin: 0;
		padding: 0;
	}
	.bars li {
		padding: 8px 0;
		border-bottom: 1px solid var(--ll-london-90);
	}
	.bar-label {
		font-size: 14px;
		color: var(--ll-london-20);
		margin-bottom: 4px;
	}
	.bar {
		display: block;
		width: 100%;
		height: 14px;
	}
	.bar rect {
		fill: var(--ll-chicago-20);
	}
	.bar-value {
		font-size: 14px;
		font-weight: 600;
		color: var(--ll-london-5);
		margin-top: 4px;
	}
	.bar-value .muted {
		font-weight: 400;
	}
	.bar-value .src {
		margin-left: 8px;
	}
	.rule {
		font-size: 12px;
		font-weight: 600;
		letter-spacing: 0.02em;
		color: var(--ll-chicago-20);
		text-decoration: none;
		border: 1px solid var(--ll-chicago-85);
		border-radius: var(--ll-radius);
		padding: 0 4px;
		white-space: nowrap;
	}
	.rule:hover {
		background: var(--ll-chicago-95);
	}
	.footnote {
		font-size: 13px;
		font-style: italic;
		line-height: 1.5;
		color: var(--ll-london-35);
		max-width: var(--ll-content-measure);
		margin: 24px 0 0;
	}
	.footnote.plain {
		font-style: normal;
		font-size: 14px;
		margin-top: 16px;
	}
	.showing {
		font-size: 15px;
		color: var(--ll-london-20);
		background: var(--ll-hk-95);
		border-left: 3px solid var(--ll-hk-25);
		padding: 8px 12px;
		margin: 0 0 12px;
		max-width: var(--ll-content-measure);
	}
	.showing .src {
		margin-left: 8px;
	}
	.link-row {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 8px 20px;
		margin: 16px 0 0;
		font-size: 15px;
		color: var(--ll-london-20);
	}
	.link-row a {
		color: var(--ll-chicago-20);
		text-underline-offset: 2px;
	}
	.copy {
		font-family: var(--ll-sans);
		font-size: 15px;
		font-weight: 600;
		color: var(--ll-chicago-20);
		background: transparent;
		border: 1px solid var(--ll-chicago-20);
		border-radius: var(--ll-radius);
		min-height: 44px;
		padding: 8px 16px;
		cursor: pointer;
	}
	.copy:hover {
		color: var(--ll-chicago-10);
		border-color: var(--ll-chicago-10);
	}
	.filters {
		display: flex;
		flex-wrap: wrap;
		gap: 16px;
		margin: 24px 0 16px;
	}
	.filters label {
		display: flex;
		flex-direction: column;
		gap: 4px;
		font-size: 14px;
		color: var(--ll-london-35);
	}
	.filters select,
	.filters input {
		font-family: var(--ll-sans);
		font-size: 15px;
		color: var(--ll-london-5);
		background: var(--ll-paper);
		border: 1px solid var(--ll-london-70);
		border-radius: var(--ll-radius);
		padding: 8px 10px;
		min-width: 200px;
	}
	.filters .search input {
		min-width: 240px;
	}
	.result-line {
		font-size: 15px;
		color: var(--ll-london-20);
		margin: 0 0 8px;
	}
	.table-wrap {
		overflow-x: auto;
	}
	table {
		border-collapse: collapse;
		width: 100%;
		font-size: 14px;
	}
	th {
		text-align: left;
		font-weight: 600;
		color: var(--ll-london-5);
		border-bottom: 1px solid var(--ll-london-20);
		padding: 8px 12px 8px 0;
		vertical-align: bottom;
	}
	td {
		border-bottom: 1px solid var(--ll-london-85);
		padding: 8px 12px 8px 0;
		vertical-align: top;
		color: var(--ll-london-20);
	}
	.num {
		text-align: right;
		font-variant-numeric: tabular-nums;
		white-space: nowrap;
	}
	.over {
		color: var(--ll-tokyo-30);
	}
	.under {
		color: var(--ll-hk-25);
	}
	td.over,
	td.under {
		font-weight: 600;
	}
	.rec {
		font: inherit;
		font-variant-numeric: tabular-nums;
		color: var(--ll-chicago-20);
		background: none;
		border: 0;
		padding: 0;
		cursor: pointer;
		text-decoration: underline;
		text-underline-offset: 2px;
	}
	.member {
		color: var(--ll-london-5);
	}
	.more {
		font-size: 12px;
		color: var(--ll-london-35);
		margin-left: 4px;
		white-space: nowrap;
	}
	.row.open td {
		border-bottom-color: transparent;
	}
	.dir {
		display: block;
		font-size: 12px;
		font-weight: 400;
	}
	/* The rule trail: one line per rule checked. Status is a word and a mark, never color alone. */
	.trail-row td {
		background: var(--ll-chicago-95);
		padding: 16px;
	}
	.trail-title {
		font-size: 14px;
		font-weight: 600;
		color: var(--ll-chicago-10);
		margin: 0 0 8px;
	}
	.trail {
		margin: 0;
		padding: 0;
		list-style: none;
	}
	.trail li {
		display: grid;
		grid-template-columns: 132px 1fr;
		gap: 12px;
		padding: 6px 0;
		border-top: 1px solid var(--ll-chicago-85);
		line-height: 1.45;
	}
	.t-status {
		font-weight: 600;
		white-space: nowrap;
	}
	.t-p .t-status {
		color: var(--ll-hk-25);
	}
	.t-f .t-status {
		color: var(--ll-tokyo-30);
	}
	.t-n .t-status,
	.t-n .t-body {
		color: var(--ll-london-35);
	}
	.t-r .t-status {
		color: var(--ll-chicago-10);
	}
	.t-r {
		font-weight: 600;
	}
	.t-body strong {
		color: var(--ll-london-5);
	}
	.t-n .t-body strong {
		color: var(--ll-london-35);
	}
	.t-first {
		display: block;
		font-weight: 600;
		color: var(--ll-tokyo-30);
	}
	.steps {
		margin: 24px 0 0;
		padding-left: 22px;
		font-size: 17px;
		line-height: 1.6;
		color: var(--ll-london-20);
	}
	.steps li {
		margin-bottom: 12px;
	}
	.steps a {
		color: var(--ll-chicago-20);
		text-underline-offset: 2px;
	}
	.actions {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 12px 24px;
	}
	.button {
		display: inline-block;
		font-size: 15px;
		font-weight: 600;
		color: var(--ll-paper) !important;
		background: var(--ll-hk-25);
		border-radius: var(--ll-radius);
		padding: 8px 16px;
		text-decoration: none;
	}
	.button:hover {
		background: var(--ll-hk-15);
	}
	.pager {
		display: flex;
		align-items: center;
		gap: 16px;
		margin-top: 16px;
		font-size: 14px;
		color: var(--ll-london-35);
	}
	.pager button {
		font-family: var(--ll-sans);
		font-size: 14px;
		font-weight: 600;
		color: var(--ll-hk-25);
		background: var(--ll-paper);
		border: 1px solid var(--ll-hk-25);
		border-radius: var(--ll-radius);
		padding: 6px 14px;
		cursor: pointer;
	}
	.pager button:hover:not(:disabled) {
		color: var(--ll-paper);
		background: var(--ll-hk-25);
	}
	.pager button:disabled {
		color: var(--ll-london-70);
		border-color: var(--ll-london-70);
		cursor: default;
	}
	.group-title {
		font-family: var(--ll-sans);
		font-size: 17px;
		font-weight: 600;
		color: var(--ll-chicago-10);
		margin: 40px 0 4px;
	}
	.group-note {
		font-size: 15px;
		color: var(--ll-london-35);
		margin: 0 0 12px;
		max-width: var(--ll-content-measure);
	}
	tr.other td {
		color: var(--ll-london-35);
	}
	button:focus-visible,
	a:focus-visible,
	select:focus-visible,
	input:focus-visible {
		outline: 2px solid var(--ll-london-5);
		outline-offset: 2px;
	}
	@media (max-width: 640px) {
		.verdict-line {
			font-size: 22px;
		}
		.lede,
		.body {
			font-size: 15px;
		}
		.stats {
			grid-template-columns: 1fr;
			gap: 16px;
		}
		.charts {
			grid-template-columns: 1fr;
			gap: 40px;
		}
		.chart-title {
			font-size: 18px;
		}
		.filters label,
		.filters select,
		.filters input,
		.filters .search input {
			width: 100%;
			min-width: 0;
		}
		.filters label {
			flex: 1 1 100%;
		}
		/* Every data table stacks each row as a block of labeled lines on phones:
		   nothing scrolls sideways, in a box or otherwise (owner rule, 2026-12-09). */
		.table-wrap {
			overflow-x: visible;
		}
		table,
		tbody,
		tr,
		td {
			display: block;
			width: 100%;
			box-sizing: border-box;
		}
		thead {
			position: absolute;
			width: 1px;
			height: 1px;
			overflow: hidden;
			clip: rect(0 0 0 0);
			white-space: nowrap;
		}
		tr {
			padding: 8px 0;
			border-bottom: 1px solid var(--ll-london-90);
		}
		/* An open record's rule trail reads as part of that record. */
		tr.row.open {
			border-bottom: none;
			padding-bottom: 0;
		}
		tr.trail-row {
			padding: 0 0 8px;
		}
		.trail-row td {
			padding: 12px;
		}
		.trail li {
			grid-template-columns: 1fr;
			gap: 2px;
		}
		.dir {
			display: inline;
		}
		.steps {
			font-size: 15px;
		}
		.bar-value .src {
			display: block;
			margin: 4px 0 0;
		}
		td {
			border: none;
			padding: 4px 12px;
		}
		td[data-label] {
			display: flex;
			justify-content: space-between;
			align-items: baseline;
			gap: 12px;
			text-align: right;
			overflow-wrap: anywhere;
		}
		td[data-label]::before {
			content: attr(data-label);
			flex: 0 0 auto;
			/* Keeps a value made of several pieces together on the right. */
			margin-right: auto;
			font-family: var(--ll-sans);
			font-size: 13px;
			text-align: left;
			font-weight: 600;
			color: var(--ll-london-35);
		}
		/* A blank cell would leave a bare label with nothing beside it. */
		td[data-label]:empty {
			display: none;
		}
	}
</style>
