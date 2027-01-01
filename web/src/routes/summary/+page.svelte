<script>
	// One page for print or "Save as PDF". Every number comes from summary.json, as on the main page.
	// A link with filters in it prints the table for those decisions; the two headline figures stay whole.
	import S from '$lib/data/summary.json';
	import { onMount } from 'svelte';
	import { DEFAULT, describe, isDefault, matches, parseView, toQuery } from '$lib/view.js';

	const v = S.verdict;
	const cls = S.classes;
	const fam = S.families;
	const nf = new Intl.NumberFormat('en-US');
	const dollars = (c) => '$' + nf.format(Math.round(Math.abs(c) / 100));
	const pct = (a, b) => ((100 * a) / b).toFixed(1) + '%';
	const count = (n) => nf.format(n);

	const ranked = cls.filter((c) => c.shown).sort((a, b) => b.over_cents + b.under_cents - (a.over_cents + a.under_cents));
	const rest = cls.filter((c) => !c.shown && c.present_count > 0);
	const sum = (list, k) => list.reduce((s, c) => s + c[k], 0);
	const by = (o) => cls.filter((c) => c.origin === o);
	const sub = by('submitted');
	const calc = by('calculated');
	const total = v.over_cents + v.under_cents;
	const wrong = (list) => sum(list, 'over_cents') + sum(list, 'under_cents');

	const labels = Object.fromEntries(cls.map((c) => [String(c.class), c.label]));
	let view = $state.raw({ ...DEFAULT });
	let note = $state('');
	let picked = $state.raw(null);
	onMount(async () => {
		const link = parseView(location.search, cls.map((c) => String(c.class)));
		if (!link.known) note = 'The link had a setting this page does not recognize, so every decision is counted below.';
		if (isDefault(link.view)) return;
		try {
			const all = await (await fetch('/data/flagged.json')).json();
			picked = all.filter((f) => matches(f, link.view));
			view = link.view;
		} catch {
			note = 'The list of decisions could not be loaded, so every decision is counted below. Reload to use the settings in the link.';
		}
	});

	// The table: each decision once, under the first rule it breaks, for the decisions in view.
	const tally = (list, name) => ({ ...name, n: list.length, over: list.reduce((s, f) => s + Math.max(f.d, 0), 0), under: list.reduce((s, f) => s + Math.max(-f.d, 0), 0) });
	const all = {
		rows: ranked.map((c) => ({ rule: c.rule, label: c.label, n: c.primary_count, over: c.over_cents, under: c.under_cents })),
		other: { n: sum(rest, 'primary_count'), over: sum(rest, 'over_cents'), under: sum(rest, 'under_cents') },
		total: { n: v.flagged_records, over: v.over_cents, under: v.under_cents }
	};
	const t = $derived(
		picked === null
			? all
			: {
					rows: ranked.map((c) => tally(picked.filter((f) => f.pk === c.class), { rule: c.rule, label: c.label })).filter((r) => r.n),
					other: tally(picked.filter((f) => rest.some((c) => c.class === f.pk)), {}),
					total: tally(picked, {})
				}
	);
</script>

<svelte:head>
	<title>Payout Math: One-Page Summary | Lailara LLC</title>
	<meta name="description" content="A one-page summary of Payout Math to print or save as a PDF: what Galewick overpaid, what it underpaid, and which rules were broken. Built on a synthetic dataset." />
	<link rel="canonical" href="https://payoutmath.lailarallc.com/summary" />
</svelte:head>

<div class="lailara-container">
	<p class="bar no-print">
		<a href={'/' + (toQuery(view) ? '?' + toQuery(view) + '#claims-title' : '')}>← Back to Payout Math</a>
		<button onclick={() => window.print()}>Print or save as a PDF</button>
	</p>

	<article class="sheet">
		<p class="brand">Lailara LLC <span>Payout Math · payoutmath.lailarallc.com</span></p>
		<h1>Galewick's {S.params.program_year} Incentive Payouts, Re-Derived From Its Own Rules</h1>
		<p class="note">
			Galewick Climate Systems is an invented HVAC manufacturer, and its figures are a synthetic dataset. Every
			figure on this page is counted, not estimated. Records as of {S.universe.as_of}.
		</p>

		<div class="heads">
			<div>
				<span class="big">{dollars(v.over_cents)}</span>
				<span>of {dollars(v.approved_cents)} approved for payout should never have been approved.</span>
			</div>
			<div>
				<span class="big">{dollars(v.under_cents)}</span>
				<span>was earned under Galewick's own rules and never paid. The two are never netted.</span>
			</div>
		</div>

		<p>
			I worked out what each of {count(S.universe.claims)} install-bonus claims and {count(S.universe.statements)}
			distributor rebate statements earned, starting from the published program rules and not from what was paid.
			{count(v.flagged_records)} payout decisions came out wrong: {count(fam.spiff.flagged_records)} on claims and
			{count(fam.tier.flagged_records)} on rebate statements. {count(v.multi_defect_records)} break more than one rule.
		</p>

		<h2>Which Rules Were Broken</h2>
		{#if note}<p class="note" role="status">{note}</p>{/if}
		<p class="note settings">
			<strong>Settings in effect:</strong> {describe(view, labels).join('. ')}.
			{#if picked !== null}{count(t.total.n)} of {count(v.flagged_records)} wrong decisions are in the table.{/if}
		</p>
		<table>
			<thead>
				<tr><th>Rule</th><th>What went wrong</th><th class="num">Decisions</th><th class="num">Overpaid</th><th class="num">Underpaid</th></tr>
			</thead>
			<tbody>
				{#each t.rows as c}
					<tr>
						<td>{c.rule}</td><td>{c.label}</td><td class="num">{count(c.n)}</td>
						<td class="num">{dollars(c.over)}</td><td class="num">{dollars(c.under)}</td>
					</tr>
				{/each}
				{#if t.other.n}
					<tr>
						<td>Other</td><td>{count(rest.length)} rules with fewer than {S.min_display} decisions each</td><td class="num">{count(t.other.n)}</td>
						<td class="num">{dollars(t.other.over)}</td><td class="num">{dollars(t.other.under)}</td>
					</tr>
				{/if}
				<tr class="total">
					<td>Total</td><td>Each decision counted once, under the first rule it breaks</td><td class="num">{count(t.total.n)}</td>
					<td class="num">{dollars(t.total.over)}</td><td class="num">{dollars(t.total.under)}</td>
				</tr>
			</tbody>
		</table>

		<h2>More Decisions Start With Members, More Dollars With Galewick</h2>
		<p>
			{pct(sum(sub, 'primary_count'), v.flagged_records)} of the wrong decisions started with something a member
			submitted, and those errors averaged {dollars(wrong(sub) / sum(sub, 'primary_count'))}. Galewick's own
			calculation errors averaged {dollars(wrong(calc) / sum(calc, 'primary_count'))} and account for
			{dollars(wrong(calc))} of the {dollars(total)} paid wrongly in either direction.
			{dollars(fam.tier.over_cents + fam.tier.under_cents)} of the total sits on {count(fam.tier.flagged_records)}
			distributor rebate statements.
		</p>

		<h2>How to Check These Figures</h2>
		<p>
			Open payoutmath.lailarallc.com and select any of the {count(v.flagged_records)} decisions. Its rule trail shows
			every rule it was checked against, in the order the rulebook sets, with the facts from the record. Each one
			can be worked out by hand from the rulebook at payoutmath.lailarallc.com/rules. I planted the errors, and the
			check finds all {count(v.flagged_records)} and flags nothing else.
		</p>
		<p class="foot">Lailara LLC · lailarallc.com · data operations, data and process hygiene, and business intelligence</p>
	</article>
</div>

<style>
	.bar {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 12px;
		max-width: 7.3in;
		margin: 0 auto 16px;
		font-size: 15px;
	}
	.bar a {
		color: var(--ll-chicago-20);
	}
	.bar button {
		font-family: var(--ll-sans);
		font-size: 15px;
		font-weight: 600;
		color: var(--ll-paper);
		background: var(--ll-hk-25);
		border: 0;
		border-radius: var(--ll-radius);
		padding: 8px 16px;
		cursor: pointer;
	}
	.bar button:hover {
		background: var(--ll-hk-15);
	}
	.bar button:focus-visible,
	.bar a:focus-visible {
		outline: 2px solid var(--ll-london-5);
		outline-offset: 2px;
	}
	.sheet {
		max-width: 7.3in;
		margin: 0 auto;
		background: var(--ll-paper);
		border: 1px solid var(--ll-london-85);
		padding: 0.5in;
		box-sizing: border-box;
		font-size: 13px;
		line-height: 1.45;
		color: var(--ll-london-20);
	}
	.brand {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
		align-items: baseline;
		gap: 4px 12px;
		font-family: var(--ll-serif);
		font-weight: 600;
		font-size: 17px;
		color: var(--ll-chicago-10);
		margin: 0 0 12px;
		padding-bottom: 8px;
		border-bottom: 2px solid var(--ll-hk-25);
	}
	.brand span {
		font-family: var(--ll-sans);
		font-weight: 400;
		font-size: 12px;
		color: var(--ll-london-35);
	}
	h1 {
		font-family: var(--ll-serif);
		font-weight: 600;
		font-size: 22px;
		line-height: 1.2;
		color: var(--ll-chicago-10);
		margin: 0 0 6px;
	}
	h2 {
		font-family: var(--ll-serif);
		font-weight: 600;
		font-size: 15px;
		color: var(--ll-chicago-10);
		margin: 14px 0 4px;
	}
	p {
		margin: 0 0 8px;
	}
	.note {
		font-size: 12px;
		color: var(--ll-london-35);
	}
	.settings {
		color: var(--ll-london-20);
	}
	.heads {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 24px;
		margin: 12px 0;
		padding: 10px 0;
		border-top: 1px solid var(--ll-london-85);
		border-bottom: 1px solid var(--ll-london-85);
	}
	.big {
		display: block;
		font-family: var(--ll-serif);
		font-weight: 600;
		font-size: 34px;
		line-height: 1.05;
		color: var(--ll-chicago-10);
	}
	table {
		border-collapse: collapse;
		width: 100%;
		font-size: 12px;
	}
	th {
		text-align: left;
		font-weight: 600;
		color: var(--ll-london-5);
		border-bottom: 1px solid var(--ll-london-20);
		padding: 3px 8px 3px 0;
	}
	td {
		border-bottom: 1px solid var(--ll-london-85);
		padding: 3px 8px 3px 0;
		vertical-align: top;
	}
	.num {
		text-align: right;
		font-variant-numeric: tabular-nums;
		white-space: nowrap;
		padding-right: 0;
	}
	.total td {
		font-weight: 600;
		color: var(--ll-london-5);
		border-bottom: 0;
	}
	.foot {
		font-size: 11px;
		color: var(--ll-london-35);
		margin: 12px 0 0;
		padding-top: 8px;
		border-top: 1px solid var(--ll-london-85);
	}
	@media (max-width: 640px) {
		.sheet {
			padding: 16px;
		}
		.heads {
			grid-template-columns: 1fr;
			gap: 12px;
		}
		/* Five short columns fit a phone once the long one wraps; nothing scrolls sideways. */
		table {
			font-size: 11px;
		}
		td,
		th {
			padding-right: 6px;
			overflow-wrap: anywhere;
		}
		.num {
			overflow-wrap: normal;
		}
	}
	@page {
		size: letter;
		margin: 0.5in;
	}
	@media print {
		.no-print {
			display: none;
		}
		/* The frame's full-height page would push a blank second sheet. */
		:global(.lailara-page) {
			min-height: 0;
			display: block;
		}
		.sheet {
			max-width: none;
			border: 0;
			padding: 0;
		}
	}
</style>
