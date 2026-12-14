const select = (selector) => document.querySelector(selector);
const searchForm = select(".search");
const searchButton = select(".search button");
const jumpForm = select("#page-jump");
const jumpButton = select("#page-jump button");
const pageInput = jumpForm.elements.page;
const previous = select("#previous");
const next = select("#next");
const message = select("#status");
const table = select("#events");
const rows = table.tBodies[0];

const PAGE_SIZE = 10;
const formatNumber = new Intl.NumberFormat("ru").format;
const formatTime = new Intl.DateTimeFormat("ru", {
  dateStyle: "short", timeStyle: "short", timeZone: "UTC",
}).format;

let activeFilters;
let currentPage = 1;
let totalPages = 0;

const date = new Date();
searchForm.elements.end.value = date.toISOString().slice(0, 10);
date.setUTCDate(date.getUTCDate() - 6);
searchForm.elements.start.value = date.toISOString().slice(0, 10);

function search(event) {
  event?.preventDefault();
  const filters = new URLSearchParams(new FormData(searchForm));
  for (const name of ["start", "end"]) {
    filters.set(name, filters.get(name).split("-").reverse().join("-"));
  }
  loadPage(1, filters);
}

function setLoading(loading) {
  searchButton.disabled = loading;
  jumpButton.disabled = loading;
  pageInput.disabled = loading;
  previous.disabled = loading || currentPage <= 1;
  next.disabled = loading || currentPage >= totalPages;
}

function showReport({ count, strongest, events }) {
  const countText = formatNumber(count);
  select("#count").textContent = countText;
  select("#strongest").textContent = strongest ? formatNumber(strongest.magnitude) : "—";
  select("#place").textContent = strongest?.place ?? "";

  rows.replaceChildren();
  for (const { occurred_at, place, magnitude } of events) {
    const row = rows.insertRow();
    row.insertCell().textContent = formatTime(new Date(occurred_at));
    row.insertCell().textContent = place;
    row.insertCell().textContent = formatNumber(magnitude);
  }

  const offset = (currentPage - 1) * PAGE_SIZE;
  const last = formatNumber(offset + events.length);
  select("#event-range").textContent = events.length
    ? `${formatNumber(offset + 1)}–${last} из ${countText}`
    : "";
  pageInput.max = totalPages;
  select("#page-total").textContent = `из ${formatNumber(totalPages)}`;
  select("#pager").hidden = totalPages < 2;
  table.hidden = events.length === 0;
  select("#results").hidden = false;

  message.textContent = "";
  if (table.hidden) {
    message.textContent = count ? "На этой странице событий нет." : "За этот период события не найдены.";
  }
}

async function loadPage(page, filters) {
  if (searchButton.disabled) return;

  const params = new URLSearchParams(filters);
  params.set("page", page);
  params.set("page_size", PAGE_SIZE);
  setLoading(true);
  message.textContent = "Получаем данные из USGS…";

  try {
    const response = await fetch(`/api/earthquakes?${params}`);
    const report = await response.json();
    if (!response.ok) {
      throw new Error(typeof report.detail === "string" ? report.detail : "Проверьте параметры запроса.");
    }

    const pages = Math.ceil(report.count / PAGE_SIZE);
    if (pages && page > pages) {
      throw new Error("Эта страница больше недоступна. Обновите результаты.");
    }

    activeFilters = filters;
    currentPage = page;
    totalPages = pages;
    showReport(report);
  } catch (error) {
    message.textContent = error instanceof TypeError ? "Сервис недоступен. Попробуйте ещё раз." : error.message;
  } finally {
    pageInput.value = currentPage;
    setLoading(false);
  }
}

function changePage(page) {
  if (page >= 1 && page <= totalPages && page !== currentPage) {
    loadPage(page, activeFilters);
  }
}

searchForm.addEventListener("submit", search);
previous.addEventListener("click", () => changePage(currentPage - 1));
next.addEventListener("click", () => changePage(currentPage + 1));
jumpForm.addEventListener("submit", (event) => {
  event.preventDefault();
  changePage(pageInput.valueAsNumber);
});
search();
