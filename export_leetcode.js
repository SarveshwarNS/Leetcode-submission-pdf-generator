/**
 * Run this script in your browser DevTools Console while logged in at https://leetcode.com.
 * It exports your latest accepted submission per solved problem into submissions_dump.json.
 */
// Optional: add already-exported titleSlugs to skip fetching their details/code.
// Example: const SKIP_SLUGS = new Set(["two-sum", "valid-parentheses"]);
const SKIP_SLUGS = new Set([]);

(async () => {
  const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  const csrfMatch = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
  const csrfToken = csrfMatch ? decodeURIComponent(csrfMatch[1]) : "";

  async function graphql(query, variables) {
    const res = await fetch("/graphql", {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        "x-csrftoken": csrfToken,
      },
      body: JSON.stringify({ query, variables }),
    });
    if (!res.ok) {
      throw new Error(`GraphQL HTTP ${res.status}`);
    }
    const json = await res.json();
    if (json.errors) {
      throw new Error(JSON.stringify(json.errors));
    }
    return json.data;
  }

  const SUBMISSION_LIST_QUERY = `
    query submissionList($offset: Int!, $limit: Int!) {
      submissionList(offset: $offset, limit: $limit) {
        hasNext
        submissions {
          id
          titleSlug
          statusDisplay
          lang
          timestamp
          runtime
          memory
        }
      }
    }
  `;

  const QUESTION_QUERY = `
    query questionData($titleSlug: String!) {
      question(titleSlug: $titleSlug) {
        questionFrontendId
        title
        titleSlug
        difficulty
        topicTags {
          name
        }
        content
      }
    }
  `;

  const SUBMISSION_DETAILS_QUERY = `
    query submissionDetails($submissionId: Int!) {
      submissionDetails(submissionId: $submissionId) {
        code
        lang {
          name
        }
      }
    }
  `;

  console.log("Fetching accepted submissions list...");
  const latestAcceptedBySlug = new Map();
  let offset = 0;
  const limit = 20;
  let hasNext = true;

  while (hasNext) {
    const data = await graphql(SUBMISSION_LIST_QUERY, { offset, limit });
    const list = data?.submissionList;
    if (!list) break;

    for (const sub of list.submissions || []) {
      if (sub.statusDisplay !== "Accepted") continue;
      if (SKIP_SLUGS.has(sub.titleSlug)) continue;
      if (!latestAcceptedBySlug.has(sub.titleSlug)) {
        latestAcceptedBySlug.set(sub.titleSlug, sub);
      }
    }
    hasNext = Boolean(list.hasNext);
    offset += limit;
    await sleep(250);
  }

  console.log(`Found ${latestAcceptedBySlug.size} unique solved problems. Fetching details...`);
  const results = [];
  let index = 0;

  for (const [slug, sub] of latestAcceptedBySlug.entries()) {
    index += 1;
    try {
      const [qData, dData] = await Promise.all([
        graphql(QUESTION_QUERY, { titleSlug: slug }),
        graphql(SUBMISSION_DETAILS_QUERY, { submissionId: Number(sub.id) }),
      ]);
      const q = qData?.question;
      const d = dData?.submissionDetails;
      if (!q || !d) continue;

      results.push({
        id: q.questionFrontendId,
        title: q.title,
        titleSlug: q.titleSlug,
        difficulty: q.difficulty,
        topicTags: (q.topicTags || []).map((t) => t.name).filter(Boolean),
        content: q.content || "",
        code: d.code || "",
        lang: d.lang?.name || sub.lang || "",
        timestamp: sub.timestamp,
        runtime: sub.runtime,
        memory: sub.memory,
      });
      if (index % 10 === 0 || index === latestAcceptedBySlug.size) {
        console.log(`Processed ${index}/${latestAcceptedBySlug.size}`);
      }
    } catch (err) {
      console.warn(`Skipped ${slug}:`, err);
    }
    await sleep(150);
  }

  const blob = new Blob([JSON.stringify(results, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "submissions_dump.json";
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
  console.log(`Done! Downloaded ${results.length} problems to submissions_dump.json.`);
})();
