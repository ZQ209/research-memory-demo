const records = [
  {
    id: 1,
    name: "nanoGPT 字符级实验",
    category: "深度学习 / 大模型",
    status: "候选",
    interest: 7.5,
    hours: 3.0,
    question: "我是否喜欢模型内部原理，并愿意继续深入？",
    evidence: "完成 300 步与 800 步训练；4 层模型验证集 Loss 降至 2.1181。",
    liked: "有潜力；希望进一步理解原理；训练提升清晰可见。",
    disliked: "目前还没有明显不喜欢的部分。",
    productivity: "核心技术理解与长期能力积累，当前生产力不直接。",
    next_action: "继续理解训练流程与 Transformer 原理",
    papers: [
      {
        title: "nanoGPT",
        url: "https://github.com/karpathy/nanoGPT",
      },
    ],
  },
  {
    id: 2,
    name: "CartPole 倒立摆控制",
    category: "控制 / 强化学习",
    status: "暂停",
    interest: 6.25,
    hours: 1.5,
    question: "我是否喜欢控制、仿真与强化学习？",
    evidence: "随机策略平均 21.8 步；手写角度与角速度规则可稳定运行。",
    liked: "能看到控制结果。",
    disliked: "手写规则阶段没有看到足够的长期潜力。",
    productivity: "较弱，当前缺少直接使用场景。",
    next_action: "",
    papers: [
      {
        title: "Gymnasium CartPole-v1 documentation",
        url: "https://gymnasium.farama.org/environments/classic_control/cart_pole/",
      },
    ],
  },
  {
    id: 3,
    name: "Boids 群体模拟",
    category: "复杂系统 / 仿真",
    status: "暂停",
    interest: 6.2,
    hours: 1.0,
    question: "少量局部规则能否产生复杂且协调的整体行为？",
    evidence: "完成分离、对齐、聚集三条规则；更喜欢系统统筹，但未看到足够生产力价值。",
    liked: "系统规划、规则设计与统筹协调。",
    disliked: "只有模拟效果，生产力价值不明显。",
    productivity: "低，难以直接转化为效率或现实产出。",
    next_action: "",
    papers: [
      {
        title: "Reynolds (1987), Flocks, Herds, and Schools",
        url: "https://doi.org/10.1145/37401.37406",
      },
    ],
  },
];

const sectionFields = [
  ["实验问题", "question"],
  ["结果证据", "evidence"],
  ["喜欢的部分", "liked"],
  ["怀疑与不足", "disliked"],
  ["生产力与现实价值", "productivity"],
  ["下一步决定", "next_action"],
];

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function tokenize(text) {
  const lowered = text.toLowerCase();
  const tokens = lowered.match(/[a-z0-9_]+/g) || [];
  const chineseRuns = lowered.match(/[\u4e00-\u9fff]+/g) || [];

  for (const run of chineseRuns) {
    if (run.length === 1) {
      tokens.push(run);
    } else {
      for (let index = 0; index < run.length - 1; index += 1) {
        tokens.push(run.slice(index, index + 2));
      }
    }
  }
  return tokens;
}

function counter(tokens) {
  const counts = new Map();
  for (const token of tokens) {
    counts.set(token, (counts.get(token) || 0) + 1);
  }
  return counts;
}

const chunks = [];
for (const record of records) {
  for (const [section, field] of sectionFields) {
    const text = (record[field] || "").trim();
    if (!text) continue;
    const indexedText = [
      record.name,
      record.category,
      section,
      text,
    ].join(" ");
    const tokens = tokenize(indexedText);
    chunks.push({
      record,
      section,
      text,
      frequency: counter(tokens),
      length: tokens.length,
    });
  }
}

const averageLength =
  chunks.reduce((sum, chunk) => sum + chunk.length, 0) / chunks.length;
const documentFrequency = new Map();
for (const chunk of chunks) {
  for (const term of chunk.frequency.keys()) {
    documentFrequency.set(term, (documentFrequency.get(term) || 0) + 1);
  }
}

function bm25Score(queryTokens, chunk) {
  const k1 = 1.5;
  const b = 0.75;
  let score = 0;

  for (const term of queryTokens) {
    const frequency = chunk.frequency.get(term) || 0;
    if (!frequency) continue;

    const df = documentFrequency.get(term) || 0;
    const idf = Math.log(1 + (chunks.length - df + 0.5) / (df + 0.5));
    const normalization =
      1 - b + (b * chunk.length) / averageLength;
    const termScore =
      (frequency * (k1 + 1)) /
      (frequency + k1 * normalization);
    score += idf * termScore;
  }
  return score;
}

function makePreview(text, maxLength = 360) {
  const compact = text.replace(/\s+/g, " ").trim();
  return compact.length <= maxLength
    ? compact
    : `${compact.slice(0, maxLength).trim()}...`;
}

function renderRecords(container = document.getElementById("record-list")) {
  container.innerHTML = records
    .map(
      (record) => `
        <article class="record-card" id="record-${record.id}">
          <div class="card-topline">
            <span class="status ${record.status === "候选" ? "candidate" : "paused"}">
              ${escapeHtml(record.status)}
            </span>
            <span class="score">${record.interest.toFixed(2)} / 10</span>
          </div>
          <h3>${escapeHtml(record.name)}</h3>
          <p class="category">${escapeHtml(record.category)}</p>

          <div class="record-fields">
            <div>
              <span>想验证的问题</span>
              <p>${escapeHtml(record.question)}</p>
            </div>
            <div>
              <span>结果与证据</span>
              <p>${escapeHtml(record.evidence)}</p>
            </div>
            <div>
              <span>喜欢的部分</span>
              <p>${escapeHtml(record.liked)}</p>
            </div>
            <div>
              <span>怀疑与不足</span>
              <p>${escapeHtml(record.disliked)}</p>
            </div>
            <div class="wide">
              <span>生产力与现实价值</span>
              <p>${escapeHtml(record.productivity)}</p>
            </div>
            ${
              record.next_action
                ? `<div class="wide">
                    <span>下一步决定</span>
                    <p>${escapeHtml(record.next_action)}</p>
                  </div>`
                : ""
            }
          </div>

          <div class="paper-links">
            <span>关联论文与资料</span>
            <div>
              ${record.papers
                .map(
                  (paper) => `
                    <a href="${escapeHtml(paper.url)}" target="_blank" rel="noopener noreferrer">
                      ${escapeHtml(paper.title)} ↗
                    </a>
                  `,
                )
                .join("")}
            </div>
          </div>

          <div class="card-meta">
            投入约 ${record.hours.toFixed(1)} 小时
          </div>
        </article>
      `,
    )
    .join("");
}

function renderSearchResults(query) {
  const resultsSection = document.getElementById("search-results");
  const recordsSection = document.getElementById("records");
  const summary = document.getElementById("result-summary");
  const queryTokens = tokenize(query);
  const ranked = chunks
    .map((chunk) => ({
      chunk,
      score: bm25Score(queryTokens, chunk),
    }))
    .filter((item) => item.score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, 8);

  if (!query.trim()) {
    resultsSection.hidden = true;
    recordsSection.hidden = false;
    summary.textContent = "显示全部记录";
    return;
  }

  recordsSection.hidden = true;
  resultsSection.hidden = false;
  summary.textContent = `找到 ${ranked.length} 条证据`;

  if (!ranked.length) {
    resultsSection.innerHTML = `
      <div class="empty-state">
        没有找到相关记录。尝试使用更具体的问题或关键词。
      </div>
    `;
    return;
  }

  resultsSection.innerHTML = ranked
    .map(
      ({ chunk, score }, index) => `
        <article class="search-result">
          <div class="result-kicker">
            <span>结果 ${index + 1}</span>
            <span>${escapeHtml(chunk.record.category)}</span>
            <span>相关度 ${score.toFixed(3)}</span>
          </div>
          <h3>${escapeHtml(chunk.record.name)}</h3>
          <h4>${escapeHtml(chunk.section)}</h4>
          <p>${escapeHtml(makePreview(chunk.text))}</p>
          <a href="#record-${chunk.record.id}" class="show-record-link">
            查看完整实验记录 ↓
          </a>
        </article>
      `,
    )
    .join("");
}

renderRecords();

const form = document.getElementById("search-form");
const input = document.getElementById("search-input");

form.addEventListener("submit", (event) => {
  event.preventDefault();
  renderSearchResults(input.value);
});

input.addEventListener("input", () => {
  renderSearchResults(input.value);
});

document.addEventListener("click", (event) => {
  const link = event.target.closest(".show-record-link");
  if (!link) return;

  event.preventDefault();
  input.value = "";
  renderSearchResults("");
  document.querySelector(link.getAttribute("href"))?.scrollIntoView({
    behavior: "smooth",
  });
});
