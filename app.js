/* Nat Habit Product Risk Radar — 100% computed from reviews.json, zero synthetic data */

(function () {
  "use strict";

  const MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const SUMMER_MONTHS = new Set([3, 4, 5, 6]); // Mar–Jun Indian summer

  const state = {
    data: null,
    scope: "all", // "all" (500 newest + full 1-3★ archive) | "newest_500"
    formulationsOnly: false,
    activeTab: "overview",
    skuSort: { key: "one_star_share", dir: "desc" },
    skuSearch: "",
    skuGapOnly: false,
    evidence: {
      label: "",
      search: "",
      rating: "all", // all | 1-2 | 1-3 | 1 | 2 | 3 | 4 | 5
      skuSlug: "",
      theme: "",
      month: "", // "" or "1".."12" or "summer"
      yearMonth: "", // "" or "YYYY-MM"
      themedOnly: false,
      sort: "date_desc",
      limit: 50,
    },
    charts: {},
  };

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtInt(n) {
    return Number(n || 0).toLocaleString("en-IN");
  }

  function fmtPct(num, den) {
    if (!den) return "0.0%";
    return ((num / den) * 100).toFixed(1) + "%";
  }

  function getActiveReviews() {
    if (!state.data) return [];
    let list =
      state.scope === "newest_500"
        ? state.data.reviews.filter((r) => r.cohort === "newest_500")
        : state.data.reviews;
    if (state.formulationsOnly) {
      list = list.filter((r) => !r.is_comb_only);
    }
    return list;
  }

  function getActiveTop40() {
    if (!state.data) return [];
    return state.formulationsOnly
      ? state.data.top_40_skus.filter((s) => !s.is_comb_only)
      : state.data.top_40_skus;
  }

  function getThemeLabel(themeId) {
    const def = (state.data?.metadata?.theme_definitions || []).find((t) => t.id === themeId);
    return def ? def.label : themeId;
  }

  function destroyChart(key) {
    if (state.charts[key]) {
      state.charts[key].destroy();
      delete state.charts[key];
    }
  }

  function switchTab(tabName) {
    state.activeTab = tabName;
    document.querySelectorAll(".tab-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.tab === tabName);
    });
    document.querySelectorAll(".tab-panel").forEach((p) => {
      p.classList.toggle("active", p.id === `tab-${tabName}`);
    });
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function openEvidence(opts) {
    state.evidence = {
      label: opts.label || "",
      search: opts.search || "",
      rating: opts.rating || "all",
      skuSlug: opts.skuSlug || "",
      theme: opts.theme || "",
      month: opts.month || "",
      yearMonth: opts.yearMonth || "",
      themedOnly: Boolean(opts.themedOnly),
      sort: opts.sort || "date_desc",
      limit: 50,
    };
    syncEvidenceControls();
    renderEvidence();
    switchTab("evidence");
  }

  function resetEvidenceFilters() {
    openEvidence({ label: "" });
  }

  /* ---------------- OVERVIEW ---------------- */
  function renderOverview() {
    const reviews = getActiveReviews();
    const total = reviews.length;
    const avg = total ? reviews.reduce((s, r) => s + r.rating, 0) / total : 0;
    const low12 = reviews.filter((r) => r.rating <= 2);
    const low13 = reviews.filter((r) => r.rating <= 3);
    const oneStarCount = reviews.filter((r) => r.rating === 1).length;

    // Amazon gap across matched Top 40 SKUs
    const top40 = getActiveTop40();
    const matched = top40.filter((s) => s.amazon && s.amazon.rating != null && s.nathabit_rating != null);
    const avgNh = matched.length ? matched.reduce((a, s) => a + s.nathabit_rating, 0) / matched.length : 0;
    const avgAm = matched.length ? matched.reduce((a, s) => a + s.amazon.rating, 0) / matched.length : 0;
    const gap = avgAm - avgNh;

    // Top 5 SKUs with the most complaints (1-3★ in active slice)
    const bySku = new Map();
    for (const r of low13) {
      const cur = bySku.get(r.sku_slug) || { slug: r.sku_slug, title: r.sku_title, total: 0, low12: 0 };
      cur.total += 1;
      if (r.rating <= 2) cur.low12 += 1;
      bySku.set(r.sku_slug, cur);
    }
    const top5 = Array.from(bySku.values())
      .sort((a, b) => b.low12 - a.low12 || b.total - a.total)
      .slice(0, 5);

    // Top theme in active slice
    const themeCounts = {};
    for (const td of state.data.metadata.theme_definitions) themeCounts[td.id] = 0;
    for (const r of reviews) {
      for (const t of r.themes) themeCounts[t] = (themeCounts[t] || 0) + 1;
    }
    const topThemeEntry = Object.entries(themeCounts).sort((a, b) => b[1] - a[1])[0];
    const topThemeLabel = topThemeEntry && topThemeEntry[1] > 0 ? getThemeLabel(topThemeEntry[0]) : "none";

    // Compute Headline Finding as one crisp sentence from live data
    const topSkuName = top5[0] ? top5[0].title : "top SKUs";
    const topSkuComplaints = top5[0] ? top5[0].total : 0;
    let headline = "";
    if (state.scope === "newest_500") {
      headline = `Across the ${fmtInt(total)} newest written reviews on nathabit.in (${state.data.metadata.sources.nathabit_in.newest_date_range[0]} to ${state.data.metadata.sources.nathabit_in.newest_date_range[1]}), zero 1-star reviews appear and 1–2★ share is just ${fmtPct(low12.length, total)} (${low12.length} reviews), yet the same ${matched.length} matched top SKUs average ${Math.abs(gap).toFixed(2)}★ lower on Amazon.in (${avgAm.toFixed(2)}★ vs ${avgNh.toFixed(2)}★).`;
    } else {
      headline = `${topSkuName} leads with ${fmtInt(topSkuComplaints)} written 1–3★ complaints as ${topThemeLabel.toLowerCase()} drives the highest product-quality leak (${fmtInt(topThemeEntry[1])} mentions), while nathabit.in averages ${Math.abs(gap).toFixed(2)}★ higher than Amazon.in across ${matched.length} matched top SKUs (${avgNh.toFixed(2)}★ vs ${avgAm.toFixed(2)}★) with zero 1★ reviews published on-site after Nov 2024.`;
    }
    document.getElementById("headlineSentence").textContent = headline;

    // KPI Cards
    document.getElementById("valTotalReviews").textContent = fmtInt(total);
    document.getElementById("metaTotalReviews").textContent =
      state.scope === "newest_500"
        ? `Newest 500 written (${state.data.metadata.sources.nathabit_in.newest_date_range[0]} → ${state.data.metadata.sources.nathabit_in.newest_date_range[1]})`
        : `${fmtInt(state.data.metadata.sources.nathabit_in.newest_written_count)} newest + ${fmtInt(state.data.metadata.sources.nathabit_in.archive_1_3_star_count)} archive 1–3★`;

    document.getElementById("valAvgRating").textContent = `${avg.toFixed(2)}★`;
    document.getElementById("metaAvgRating").textContent = `${fmtInt(oneStarCount)} one-star · ${fmtInt(low13.length)} 1–3★ in slice`;

    document.getElementById("valLowStarShare").textContent = fmtPct(low12.length, total);
    document.getElementById("metaLowStarShare").textContent = `${fmtInt(low12.length)} reviews of ${fmtInt(total)} · Click for evidence →`;

    document.getElementById("valAmazonGap").textContent = `${gap >= 0 ? "+" : ""}${gap.toFixed(2)}★`;
    document.getElementById("metaAmazonGap").textContent = `Amazon ${avgAm.toFixed(2)}★ vs nathabit.in ${avgNh.toFixed(2)}★ (${matched.length}/${top40.length} exact matches)`;

    // Wire KPI click handlers
    document.getElementById("kpiTotalReviews").onclick = () =>
      openEvidence({ label: `All ${fmtInt(total)} reviews in active slice` });
    document.getElementById("kpiAvgRating").onclick = () =>
      openEvidence({ label: `All reviews sorted lowest rating first`, sort: "rating_asc" });
    document.getElementById("kpiLowStarShare").onclick = () =>
      openEvidence({ label: `1–2★ complaints (${fmtInt(low12.length)} reviews)`, rating: "1-2", sort: "date_desc" });
    document.getElementById("kpiAmazonGap").onclick = () => {
      state.skuSort = { key: "rating_gap", dir: "asc" };
      renderSkusTable();
      switchTab("skus");
    };

    // Render Top 5 Complaint SKUs chart & list
    destroyChart("top5");
    const ctxTop5 = document.getElementById("top5Chart").getContext("2d");
    state.charts.top5 = new Chart(ctxTop5, {
      type: "bar",
      data: {
        labels: top5.map((s) => (s.title.length > 34 ? s.title.slice(0, 32) + "…" : s.title)),
        datasets: [
          {
            label: "1–2★ Complaints",
            data: top5.map((s) => s.low12),
            backgroundColor: "#c84b31",
            borderRadius: 5,
          },
          {
            label: "3★ Reviews",
            data: top5.map((s) => s.total - s.low12),
            backgroundColor: "#e6a15c",
            borderRadius: 5,
          },
        ],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        onClick: (_, elements) => {
          if (elements.length) {
            const sku = top5[elements[0].index];
            openEvidence({
              label: `SKU: ${sku.title} (1–3★ complaints)`,
              skuSlug: sku.slug,
              rating: "1-3",
            });
          }
        },
        plugins: {
          legend: { position: "bottom", labels: { boxWidth: 12, font: { family: "DM Sans" } } },
        },
        scales: {
          x: { stacked: true, beginAtZero: true, grid: { color: "#efe8dc" } },
          y: { stacked: true, grid: { display: false } },
        },
      },
    });

    const listEl = document.getElementById("top5List");
    listEl.innerHTML = top5
      .map(
        (s, i) => `
        <button type="button" class="ranked-item" data-sku="${esc(s.slug)}">
          <span class="ranked-left">
            <span class="ranked-num">${i + 1}</span>
            <span class="ranked-title">${esc(s.title)}</span>
          </span>
          <span class="ranked-count">${fmtInt(s.total)} complaints (${fmtInt(s.low12)} 1–2★) →</span>
        </button>`
      )
      .join("");
    listEl.querySelectorAll(".ranked-item").forEach((btn) => {
      btn.addEventListener("click", () => {
        const slug = btn.dataset.sku;
        const found = top5.find((x) => x.slug === slug);
        openEvidence({
          label: `SKU: ${found ? found.title : slug} (1–3★ complaints)`,
          skuSlug: slug,
          rating: "1-3",
        });
      });
    });

    // Render Rating Distribution chart (active slice)
    const starCounts = [1, 2, 3, 4, 5].map((st) => reviews.filter((r) => r.rating === st).length);
    destroyChart("ratingDist");
    const ctxDist = document.getElementById("ratingDistChart").getContext("2d");
    state.charts.ratingDist = new Chart(ctxDist, {
      type: "bar",
      data: {
        labels: ["1★", "2★", "3★", "4★", "5★"],
        datasets: [
          {
            label: "Written reviews in slice",
            data: starCounts,
            backgroundColor: ["#c84b31", "#dc7653", "#d9822b", "#529471", "#1b4332"],
            borderRadius: 6,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        onClick: (_, elements) => {
          if (elements.length) {
            const star = String(elements[0].index + 1);
            openEvidence({ label: `${star}★ reviews in active slice`, rating: star });
          }
        },
        plugins: { legend: { display: false } },
        scales: {
          y: { beginAtZero: true, grid: { color: "#efe8dc" } },
          x: { grid: { display: false } },
        },
      },
    });

    // Channel Reality Check callout (computed from full catalog metadata)
    const srcNh = state.data.metadata.sources.nathabit_in;
    const cat12 = (srcNh.catalog_star_counts["1"] || 0) + (srcNh.catalog_star_counts["2"] || 0);
    const catTot = srcNh.total_catalog_reviews;
    document.getElementById("channelCallout").innerHTML = `
      <strong>Site-wide moderation &amp; channel gap:</strong> Across all ${fmtInt(srcNh.products_scanned)} products on <code>nathabit.in</code> (${fmtInt(catTot)} total ratings), only <strong>${fmtInt(cat12)} (${fmtPct(cat12, catTot)})</strong> are 1–2★, and <strong>zero 1★ reviews</strong> appear after Nov 2024. On <code>Amazon.in</code>, the ${matched.length} matched top SKUs average <strong>${avgAm.toFixed(2)}★</strong> vs <strong>${avgNh.toFixed(2)}★</strong> on D2C. Blinkit &amp; Zepto web storefronts do not display public ratings.
    `;
  }

  /* ---------------- SKUS TABLE ---------------- */
  function getEnrichedSkus() {
    const reviews = getActiveReviews();
    const bySlug = new Map();
    for (const r of reviews) {
      const entry = bySlug.get(r.sku_slug) || { all: 0, low13: 0 };
      entry.all += 1;
      if (r.rating <= 3) entry.low13 += 1;
      bySlug.set(r.sku_slug, entry);
    }

    return getActiveTop40().map((s) => {
      const tot = s.nathabit_review_count || 0;
      const one = s.star_counts?.["1"] || 0;
      const oneShare = tot ? (one / tot) * 100 : 0;
      const amRating = s.amazon?.rating ?? null;
      const amCount = s.amazon?.review_count ?? null;
      const gap = amRating != null && s.nathabit_rating != null ? amRating - s.nathabit_rating : null;
      const revStats = bySlug.get(s.slug) || { all: 0, low13: 0 };
      return {
        ...s,
        one_star_share: oneShare,
        amazon_rating: amRating,
        amazon_count: amCount,
        rating_gap: gap,
        collected_reviews: revStats.all,
        collected_complaints: revStats.low13,
      };
    });
  }

  function renderSkusTable() {
    let rows = getEnrichedSkus();
    const q = state.skuSearch.trim().toLowerCase();
    if (q) {
      rows = rows.filter(
        (r) => r.title.toLowerCase().includes(q) || (r.category || "").toLowerCase().includes(q) || r.slug.includes(q)
      );
    }
    if (state.skuGapOnly) {
      rows = rows.filter((r) => r.rating_gap != null && r.rating_gap <= -0.5);
    }

    const { key, dir } = state.skuSort;
    const mult = dir === "asc" ? 1 : -1;
    rows.sort((a, b) => {
      const va = a[key];
      const vb = b[key];
      if (va == null && vb == null) return 0;
      if (va == null) return 1;
      if (vb == null) return -1;
      if (typeof va === "string") return va.localeCompare(vb) * mult;
      return (va - vb) * mult;
    });

    document.querySelectorAll("#skuTable th.sortable").forEach((th) => {
      th.classList.remove("sort-asc", "sort-desc");
      if (th.dataset.sort === key) {
        th.classList.add(dir === "asc" ? "sort-asc" : "sort-desc");
      }
    });

    const tbody = document.getElementById("skuTableBody");
    if (!rows.length) {
      tbody.innerHTML = `<tr><td colspan="10" style="text-align:center;padding:24px;color:var(--text-muted)">No SKUs match the current filter.</td></tr>`;
      return;
    }

    tbody.innerHTML = rows
      .map((r) => {
        const riskCls = r.one_star_share >= 2 ? "risk-high" : r.one_star_share >= 0.5 ? "risk-med" : "risk-low";
        const gapHtml =
          r.rating_gap == null
            ? "—"
            : `<span class="${r.rating_gap < 0 ? "gap-neg" : "gap-pos"}">${r.rating_gap >= 0 ? "+" : ""}${r.rating_gap.toFixed(1)}★</span>`;
        const amRatingHtml = r.amazon_rating != null ? `${r.amazon_rating.toFixed(1)}★` : `<span class="qc-muted">No exact match</span>`;
        const amCountHtml = r.amazon_count != null ? fmtInt(r.amazon_count) : "—";
        return `
          <tr data-slug="${esc(r.slug)}" title="Click to open verbatim reviews for ${esc(r.title)}">
            <td class="num">${r.rank}</td>
            <td class="sku-name-cell">
              ${esc(r.title)}
              <span class="sku-cat-sub">${esc(r.category)}</span>
            </td>
            <td class="num">${r.nathabit_rating != null ? r.nathabit_rating.toFixed(1) + "★" : "—"}</td>
            <td class="num">${fmtInt(r.nathabit_review_count)}</td>
            <td class="num"><span class="risk-pill ${riskCls}">${r.one_star_share.toFixed(2)}%</span></td>
            <td class="num">${amRatingHtml}</td>
            <td class="num">${amCountHtml}</td>
            <td class="num">${gapHtml}</td>
            <td class="num"><strong>${fmtInt(r.collected_complaints)}</strong> <span class="qc-muted">/ ${fmtInt(r.collected_reviews)}</span></td>
            <td><span class="qc-muted">Not public on web</span></td>
          </tr>`;
      })
      .join("");

    tbody.querySelectorAll("tr[data-slug]").forEach((tr) => {
      tr.addEventListener("click", () => {
        const slug = tr.dataset.slug;
        const sku = state.data.top_40_skus.find((x) => x.slug === slug);
        openEvidence({
          label: `SKU: ${sku ? sku.title : slug}`,
          skuSlug: slug,
          sort: "rating_asc",
        });
      });
    });
  }

  /* ---------------- THEMES ---------------- */
  function renderThemes() {
    const reviews = getActiveReviews();
    const defs = state.data.metadata.theme_definitions;

    const themeStats = defs.map((td) => {
      const matched = reviews
        .filter((r) => r.themes.includes(td.id))
        .sort((a, b) => a.rating - b.rating || b.date.localeCompare(a.date));
      return { ...td, count: matched.length, reviews: matched };
    });

    const sortedForChart = [...themeStats].sort((a, b) => b.count - a.count);

    destroyChart("themes");
    const ctx = document.getElementById("themesChart").getContext("2d");
    state.charts.themes = new Chart(ctx, {
      type: "bar",
      data: {
        labels: sortedForChart.map((t) => t.label),
        datasets: [
          {
            label: "Complaint reviews mentioning theme",
            data: sortedForChart.map((t) => t.count),
            backgroundColor: ["#c84b31", "#d4633b", "#d9822b", "#b45309", "#2d6a4f", "#52796f"],
            borderRadius: 6,
          },
        ],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        onClick: (_, elements) => {
          if (elements.length) {
            const t = sortedForChart[elements[0].index];
            openEvidence({ label: `Theme: ${t.label} (${fmtInt(t.count)} reviews)`, theme: t.id });
          }
        },
        plugins: { legend: { display: false } },
        scales: {
          x: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: "#efe8dc" } },
          y: { grid: { display: false } },
        },
      },
    });

    const grid = document.getElementById("themeQuotesGrid");
    grid.innerHTML = sortedForChart
      .map((t) => {
        const sample = t.reviews.slice(0, 3);
        const quotesHtml = sample.length
          ? sample
              .map((r) => {
                const text = [r.title, r.body].filter(Boolean).join(" — ");
                const truncated = text.length > 240 ? text.slice(0, 237) + "…" : text;
                return `
                  <div class="quote-item">
                    <p class="quote-text">“${esc(truncated)}”</p>
                    <div class="quote-meta">
                      <span class="star-tag s${r.rating}">${r.rating}★</span>
                      <span>${esc(r.date)}</span>
                      <span>· ${esc(r.sku_title)}</span>
                    </div>
                  </div>`;
              })
              .join("")
          : `<p class="card-sub">No matching 1–3★ complaints in the currently selected slice. Switch to <strong>Full Risk Corpus</strong> above to view historical 1–3★ complaints for this theme.</p>`;

        return `
          <article class="theme-card">
            <div class="theme-card-head">
              <h3>${esc(t.label)}</h3>
              <button type="button" class="count-chip" data-theme="${esc(t.id)}">${fmtInt(t.count)} reviews →</button>
            </div>
            ${quotesHtml}
          </article>`;
      })
      .join("");

    grid.querySelectorAll(".count-chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        const tid = btn.dataset.theme;
        const found = themeStats.find((x) => x.id === tid);
        openEvidence({
          label: `Theme: ${found ? found.label : tid} (${fmtInt(found ? found.count : 0)} reviews)`,
          theme: tid,
          sort: "rating_asc",
        });
      });
    });
  }

  /* ---------------- SEASONALITY ---------------- */
  function renderSeason() {
    const reviews = getActiveReviews();
    const low12 = reviews.filter((r) => r.rating <= 2 && r.calendar_month);
    const themed = reviews.filter((r) => r.themes.length > 0 && r.calendar_month);

    const lowByMonth = Array(12).fill(0);
    const themedByMonth = Array(12).fill(0);
    for (const r of low12) lowByMonth[r.calendar_month - 1] += 1;
    for (const r of themed) themedByMonth[r.calendar_month - 1] += 1;

    const summerLow = low12.filter((r) => SUMMER_MONTHS.has(r.calendar_month)).length;
    const summerThemed = themed.filter((r) => SUMMER_MONTHS.has(r.calendar_month)).length;

    let peakIdx = 0;
    for (let i = 1; i < 12; i++) {
      if (lowByMonth[i] > lowByMonth[peakIdx]) peakIdx = i;
    }

    document.getElementById("valSummerShare").textContent = fmtPct(summerLow, low12.length);
    document.getElementById("metaSummerShare").textContent = `${fmtInt(summerLow)} of ${fmtInt(low12.length)} 1–2★ (baseline 33.3%)`;
    document.getElementById("valSummerThemed").textContent = fmtPct(summerThemed, themed.length);
    document.getElementById("metaSummerThemed").textContent = `${fmtInt(summerThemed)} of ${fmtInt(themed.length)} themed complaints`;
    document.getElementById("valPeakMonth").textContent = low12.length ? `${MONTH_NAMES[peakIdx]} (${fmtInt(lowByMonth[peakIdx])})` : "—";
    document.getElementById("metaPeakMonth").textContent = low12.length
      ? `${fmtInt(themedByMonth[peakIdx])} themed complaints in ${MONTH_NAMES[peakIdx]} · Click →`
      : "No 1–2★ reviews in slice";

    document.getElementById("kpiSummerShare").onclick = () =>
      openEvidence({ label: `Summer (Mar–Jun) 1–2★ complaints`, rating: "1-2", month: "summer" });
    document.getElementById("kpiSummerThemed").onclick = () =>
      openEvidence({ label: `Summer (Mar–Jun) themed quality complaints`, month: "summer", themedOnly: true });
    document.getElementById("kpiPeakMonth").onclick = () =>
      openEvidence({ label: `${MONTH_NAMES[peakIdx]} 1–2★ complaints`, rating: "1-2", month: String(peakIdx + 1) });

    // Monthly Season Chart
    destroyChart("season");
    const ctxSeason = document.getElementById("seasonChart").getContext("2d");
    state.charts.season = new Chart(ctxSeason, {
      data: {
        labels: MONTH_NAMES,
        datasets: [
          {
            type: "bar",
            label: "1–2★ Complaints",
            data: lowByMonth,
            backgroundColor: MONTH_NAMES.map((_, i) => (SUMMER_MONTHS.has(i + 1) ? "#c84b31" : "#9db5a7")),
            borderRadius: 5,
          },
          {
            type: "line",
            label: "Themed Quality Complaints",
            data: themedByMonth,
            borderColor: "#1b4332",
            backgroundColor: "#1b4332",
            tension: 0.25,
            borderWidth: 2.5,
            pointRadius: 4,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        onClick: (_, elements) => {
          if (elements.length) {
            const mIdx = elements[0].index;
            openEvidence({
              label: `${MONTH_NAMES[mIdx]} 1–2★ complaints`,
              rating: "1-2",
              month: String(mIdx + 1),
            });
          }
        },
        plugins: {
          legend: { position: "bottom", labels: { boxWidth: 12 } },
        },
        scales: {
          y: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: "#efe8dc" } },
          x: { grid: { display: false } },
        },
      },
    });

    // Year-Month Timeline Chart (1-2★ over time)
    const ymMap = new Map();
    for (const r of low12) {
      if (!r.month) continue;
      ymMap.set(r.month, (ymMap.get(r.month) || 0) + 1);
    }
    const ymKeys = Array.from(ymMap.keys()).sort();

    destroyChart("timeline");
    const ctxTime = document.getElementById("timelineChart").getContext("2d");
    state.charts.timeline = new Chart(ctxTime, {
      type: "bar",
      data: {
        labels: ymKeys,
        datasets: [
          {
            label: "Published 1–2★ reviews",
            data: ymKeys.map((k) => ymMap.get(k)),
            backgroundColor: ymKeys.map((k) => (k >= "2025-01" ? "#b45309" : "#2d6a4f")),
            borderRadius: 3,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        onClick: (_, elements) => {
          if (elements.length) {
            const ym = ymKeys[elements[0].index];
            openEvidence({
              label: `1–2★ reviews in ${ym}`,
              rating: "1-2",
              yearMonth: ym,
            });
          }
        },
        plugins: { legend: { display: false } },
        scales: {
          y: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: "#efe8dc" } },
          x: { grid: { display: false }, ticks: { maxTicksLimit: 12 } },
        },
      },
    });
  }

  /* ---------------- EVIDENCE ---------------- */
  function populateEvidenceDropdowns() {
    const skuSel = document.getElementById("evSku");
    const skuMap = new Map();
    for (const r of state.data.reviews) {
      if (!skuMap.has(r.sku_slug)) skuMap.set(r.sku_slug, r.sku_title);
    }
    const sortedSkus = Array.from(skuMap.entries()).sort((a, b) => a[1].localeCompare(b[1]));
    skuSel.innerHTML =
      `<option value="">All SKUs (${sortedSkus.length})</option>` +
      sortedSkus.map(([slug, title]) => `<option value="${esc(slug)}">${esc(title)}</option>`).join("");

    const themeSel = document.getElementById("evTheme");
    themeSel.innerHTML =
      `<option value="">All Themes</option>` +
      state.data.metadata.theme_definitions
        .map((t) => `<option value="${esc(t.id)}">${esc(t.label)}</option>`)
        .join("");

    const monthSel = document.getElementById("evMonth");
    monthSel.innerHTML =
      `<option value="">All Months</option>` +
      `<option value="summer">Summer (Mar–Jun)</option>` +
      MONTH_NAMES.map((m, i) => `<option value="${i + 1}">${m}</option>`).join("");
  }

  function syncEvidenceControls() {
    const ev = state.evidence;
    document.getElementById("evSearch").value = ev.search;
    document.getElementById("evSku").value = ev.skuSlug;
    document.getElementById("evTheme").value = ev.theme;
    document.getElementById("evMonth").value = ev.month;
    document.getElementById("evSort").value = ev.sort;
    document.querySelectorAll("#evRatingPills .pill").forEach((p) => {
      p.classList.toggle("active", p.dataset.rating === ev.rating);
    });
  }

  function getFilteredEvidence() {
    const ev = state.evidence;
    let list = getActiveReviews();

    if (ev.rating === "1-2") list = list.filter((r) => r.rating <= 2);
    else if (ev.rating === "1-3") list = list.filter((r) => r.rating <= 3);
    else if (ev.rating !== "all") list = list.filter((r) => r.rating === Number(ev.rating));

    if (ev.skuSlug) list = list.filter((r) => r.sku_slug === ev.skuSlug);
    if (ev.theme) list = list.filter((r) => r.themes.includes(ev.theme));
    if (ev.themedOnly) list = list.filter((r) => r.themes.length > 0);
    if (ev.yearMonth) list = list.filter((r) => r.month === ev.yearMonth);
    if (ev.month === "summer") list = list.filter((r) => SUMMER_MONTHS.has(r.calendar_month));
    else if (ev.month) list = list.filter((r) => r.calendar_month === Number(ev.month));

    const q = ev.search.trim().toLowerCase();
    if (q) {
      list = list.filter(
        (r) =>
          (r.body || "").toLowerCase().includes(q) ||
          (r.title || "").toLowerCase().includes(q) ||
          (r.sku_title || "").toLowerCase().includes(q) ||
          (r.author || "").toLowerCase().includes(q)
      );
    }

    const sorted = [...list];
    if (ev.sort === "date_desc") sorted.sort((a, b) => b.date.localeCompare(a.date));
    else if (ev.sort === "date_asc") sorted.sort((a, b) => a.date.localeCompare(b.date));
    else if (ev.sort === "rating_asc") sorted.sort((a, b) => a.rating - b.rating || b.date.localeCompare(a.date));
    else if (ev.sort === "rating_desc") sorted.sort((a, b) => b.rating - a.rating || b.date.localeCompare(a.date));

    return sorted;
  }

  function renderEvidence() {
    const ev = state.evidence;
    const filtered = getFilteredEvidence();

    const banner = document.getElementById("activeFilterBanner");
    if (ev.label || ev.yearMonth || ev.themedOnly) {
      banner.classList.remove("hidden");
      document.getElementById("activeFilterText").textContent =
        `Showing evidence for: ${ev.label || ev.yearMonth} (${fmtInt(filtered.length)} matching verbatim reviews)`;
    } else {
      banner.classList.add("hidden");
    }

    document.getElementById("evidenceCountBadge").textContent = fmtInt(filtered.length);
    document.getElementById("evSummary").textContent = `Showing ${fmtInt(Math.min(ev.limit, filtered.length))} of ${fmtInt(filtered.length)} verbatim reviews`;

    const container = document.getElementById("evidenceList");
    if (!filtered.length) {
      container.innerHTML = `<div class="card" style="text-align:center;color:var(--text-muted)">No reviews match the current filter. Try resetting filters or switching to the <strong>Full Risk Corpus</strong> slice.</div>`;
      document.getElementById("loadMoreBtn").classList.add("hidden");
      return;
    }

    const slice = filtered.slice(0, ev.limit);
    container.innerHTML = slice
      .map((r) => {
        const themePills = r.themes
          .map((t) => `<span class="theme-pill">${esc(getThemeLabel(t))}</span>`)
          .join("");
        const cohortLabel = r.cohort === "newest_500" ? "Newest 500" : "1–3★ Archive";
        return `
          <article class="review-card">
            <div class="review-top">
              <div class="review-badges">
                <span class="rating-badge r${r.rating}">${r.rating}★</span>
                <span class="cohort-badge">${cohortLabel}</span>
                ${themePills}
              </div>
              <time class="review-date" datetime="${esc(r.date)}">${esc(r.date)}</time>
            </div>
            ${r.title ? `<p class="review-title">${esc(r.title)}</p>` : ""}
            <p class="review-body">${esc(r.body)}</p>
            <div class="review-foot">
              <span><strong>SKU:</strong> <a href="${esc(r.url)}" target="_blank" rel="noopener">${esc(r.sku_title)}</a></span>
              <span>Reviewer: ${esc(r.author)} · ID: ${esc(r.id)}</span>
            </div>
          </article>`;
      })
      .join("");

    const loadMoreBtn = document.getElementById("loadMoreBtn");
    if (filtered.length > ev.limit) {
      loadMoreBtn.classList.remove("hidden");
      loadMoreBtn.textContent = `Load more (${fmtInt(filtered.length - ev.limit)} remaining)`;
    } else {
      loadMoreBtn.classList.add("hidden");
    }
  }

  /* ---------------- RENDER ALL ---------------- */
  function renderAll() {
    const srcNh = state.data.metadata.sources.nathabit_in;
    document.getElementById("skuCountBadge").textContent = getActiveTop40().length;
    document.getElementById("countAll").textContent = fmtInt(srcNh.total_stored_reviews);
    document.getElementById("countNewest").textContent = fmtInt(srcNh.newest_written_count);
    const combNote = state.formulationsOnly ? " · Wooden combs excluded" : "";
    document.getElementById("scopeHint").textContent =
      state.scope === "newest_500"
        ? `Exact 500 newest written (${srcNh.newest_date_range[0]} to ${srcNh.newest_date_range[1]})${combNote}`
        : `500 newest + ${fmtInt(srcNh.archive_1_3_star_count)} unique archive 1–3★ (${fmtInt(srcNh.syndicated_duplicates_removed || 0)} combo dupes removed)${combNote}`;

    renderOverview();
    renderSkusTable();
    renderThemes();
    renderSeason();
    renderEvidence();
  }

  function wireEvents() {
    // Tabs
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    // Scope toggle
    document.querySelectorAll("#scopeToggle .seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.scope = btn.dataset.scope;
        document.querySelectorAll("#scopeToggle .seg-btn").forEach((b) =>
          b.classList.toggle("active", b.dataset.scope === state.scope)
        );
        renderAll();
      });
    });

    // Formulations-only toggle
    document.getElementById("formulationsOnlyToggle").addEventListener("change", (e) => {
      state.formulationsOnly = e.target.checked;
      renderAll();
    });

    // SKU table sorting & filters
    document.querySelectorAll("#skuTable th.sortable").forEach((th) => {
      th.addEventListener("click", () => {
        const key = th.dataset.sort;
        if (state.skuSort.key === key) {
          state.skuSort.dir = state.skuSort.dir === "desc" ? "asc" : "desc";
        } else {
          state.skuSort = { key, dir: key === "title" || key === "rank" || key === "rating_gap" ? "asc" : "desc" };
        }
        renderSkusTable();
      });
    });

    document.getElementById("skuSearch").addEventListener("input", (e) => {
      state.skuSearch = e.target.value;
      renderSkusTable();
    });
    document.getElementById("skuGapOnly").addEventListener("change", (e) => {
      state.skuGapOnly = e.target.checked;
      renderSkusTable();
    });

    // Evidence filters
    document.getElementById("evSearch").addEventListener("input", (e) => {
      state.evidence.search = e.target.value;
      state.evidence.limit = 50;
      renderEvidence();
    });
    document.getElementById("evSku").addEventListener("change", (e) => {
      state.evidence.skuSlug = e.target.value;
      state.evidence.label = "";
      state.evidence.limit = 50;
      renderEvidence();
    });
    document.getElementById("evTheme").addEventListener("change", (e) => {
      state.evidence.theme = e.target.value;
      state.evidence.label = "";
      state.evidence.limit = 50;
      renderEvidence();
    });
    document.getElementById("evMonth").addEventListener("change", (e) => {
      state.evidence.month = e.target.value;
      state.evidence.yearMonth = "";
      state.evidence.label = "";
      state.evidence.limit = 50;
      renderEvidence();
    });
    document.getElementById("evSort").addEventListener("change", (e) => {
      state.evidence.sort = e.target.value;
      renderEvidence();
    });
    document.querySelectorAll("#evRatingPills .pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        state.evidence.rating = pill.dataset.rating;
        state.evidence.label = "";
        state.evidence.limit = 50;
        syncEvidenceControls();
        renderEvidence();
      });
    });
    document.getElementById("clearEvidenceFilters").addEventListener("click", resetEvidenceFilters);
    document.getElementById("bannerClearBtn").addEventListener("click", resetEvidenceFilters);
    document.getElementById("loadMoreBtn").addEventListener("click", () => {
      state.evidence.limit += 50;
      renderEvidence();
    });
  }

  async function init() {
    wireEvents();
    try {
      const resp = await fetch("./reviews.json");
      if (!resp.ok) throw new Error(`HTTP ${resp.status} loading reviews.json`);
      state.data = await resp.json();
      document.getElementById("loadingBanner").classList.add("hidden");
      document.getElementById("skuCountBadge").textContent = state.data.top_40_skus.length;
      document.getElementById("footerMeta").textContent =
        `Collected ${state.data.metadata.collected_at.slice(0, 10)} from nathabit.in (${fmtInt(state.data.metadata.sources.nathabit_in.products_scanned)} SKUs) & Amazon.in · Static app powered by reviews.json`;
      populateEvidenceDropdowns();
      renderAll();
    } catch (err) {
      document.getElementById("loadingBanner").classList.add("hidden");
      const errEl = document.getElementById("errorBanner");
      errEl.classList.remove("hidden");
      errEl.innerHTML = `Could not load <code>reviews.json</code> (${esc(err.message)}). If opening locally, serve this folder over HTTP (e.g. <code>python3 -m http.server</code>) or deploy to GitHub Pages.`;
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
