<script>
	// One page for print or "Save as PDF". Every number comes from summary.json, as on the main page.
	import S from '$lib/data/summary.json';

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
</script>

<svelte:head>
	<title>Payout Math: One-Page Summary | Lailara LLC</title>
	<meta name="description" content="A one-page summary of Payout Math to print or save as a PDF: what Galewick overpaid, what it underpaid, and which rules were broken. Built on a synthetic dataset." />
	<link rel="canonical" href="https://payoutmath.lailarallc.com/summary" />
</svelte:head>

<div class="lailara-container">
	<p class="bar no-print">
		<a href="/">← Back to Payout Math</a>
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
		<table>
			<thead>
				<tr><th>Rule</th><th>What went wrong</th><th class="num">Decisions</th><th class="num">Overpaid</th><th class="num">Underpaid</th></tr>
			</thead>
			<tbody>
				{#each ranked as c}
					<tr>
						<td>{c.rule}</td><td>{c.label}</td><td class="num">{count(c.primary_count)}</td>
						<td class="num">{dollars(c.over_cents)}</td><td class="num">{dollars(c.under_cents)}</td>
					</tr>
				{/each}
				<tr>
					<td>Other</td><td>{count(rest.length)} rules with fewer than {S.min_display} decisions each</td><td class="num">{count(sum(rest, 'primary_count'))}</td>
					<td class="num">{dollars(sum(rest, 'over_cents'))}</td><td class="num">{dollars(sum(rest, 'under_cents'))}</td>
				</tr>
				<tr class="total">
					<td>Total</td><td>Each decision counted once, under the first rule it breaks</td><td class="num">{count(v.flagged_records)}</td>
					<td class="num">{dollars(v.over_cents)}</td><td class="num">{dollars(v.under_cents)}</td>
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
