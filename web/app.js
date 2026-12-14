const searchForm = document.querySelector(".search");
const searchButton = searchForm.querySelector("button");
const status = document.querySelector("#status");
const results = document.querySelector("#results");
const count = document.querySelector("#count");
const strongest = document.querySelector("#strongest");
const place = document.querySelector("#place");
const table = document.querySelector("#events");
const rows = table.tBodies[0];
const pager = document.querySelector("#pager");
const previous = document.querySelector("#previous");
const next = document.querySelector("#next");
const jumpForm = document.querySelector("#page-jump");
const pageInput = jumpForm.elements.page;
const jumpButton = jumpForm.querySelector("button");
const pageTotal = document.querySelector("#page-total");
const eventRange = document.querySelector("#event-range");
const PAGE_SIZE = 10;
const number = new Intl.NumberFormat("ru");
const time = new Intl.DateTimeFormat("ru", {
  dateStyle: "short", timeStyle: "short", timeZone: "UTC",
});

let activeFilters;
let currentPage = 1;
let totalPages = 0;
let loading = false;

const today = new Date();
const weekStart = new Date(today);
weekStart.setUTCDate(weekStart.getUTCDate() - 6);
searchForm.elements.start.value = weekStart.toISOString().slice(0, 10);
searchForm.elements.end.value = today.toISOString().slice(0, 10);

function readFilters() {
  const params = new URLSearchParams(new FormData(searchForm));
  for (const name of ["start", "end"]) {
    params.set(name, params.get(name).split("-").reverse().join("-"));
  }
  return params;
}

function updateControls() {
  searchButton.disabled = loading;
  pager.hidden = totalPages < 2;
  previous.disabled = loading || currentPage <= 1;
  next.disabled = loading || currentPage >= totalPages;
  jumpButton.disabled = loading;
  pageInput.disabled = loading;
}

async function loadPage(page, filters) {
  if (loading) return;

  const params = new URLSearchParams(filters);
  params.set("page", page);
  params.set("page_size", PAGE_SIZE);
  loading = true;
  updateControls();
  status.textContent = "Получаем данные из USGS…";

  try {
    const response = await fetch("/api/earthquakes?" + params);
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

    count.textContent = number.format(report.count);
    strongest.textContent = report.strongest ? number.format(report.strongest.magnitude) : "—";
    place.textContent = report.strongest?.place ?? "";
    rows.replaceChildren();
    for (const event of report.events) {
      const row = rows.insertRow();
      row.insertCell().textContent = time.format(new Date(event.occurred_at));
      row.insertCell().textContent = event.place;
      row.insertCell().textContent = number.format(event.magnitude);
    }

    const offset = (page - 1) * PAGE_SIZE;
    eventRange.textContent = report.events.length
      ? number.format(offset + 1) + "–" + number.format(offset + report.events.length) + " из " + number.format(report.count)
      : "";
    pageInput.max = totalPages;
    pageTotal.textContent = "из " + number.format(totalPages);
    table.hidden = report.events.length === 0;
    if (report.events.length) {
      status.textContent = "";
    } else {
      status.textContent = report.count ? "На этой странице событий нет." : "За этот период события не найдены.";
    }
    results.hidden = false;
  } catch (error) {
    status.textContent = error instanceof TypeError ? "Сервис недоступен. Попробуйте ещё раз." : error.message;
  } finally {
    pageInput.value = currentPage;
    loading = false;
    updateControls();
  }
}

function changePage(page) {
  if (page >= 1 && page <= totalPages && page !== currentPage) {
    loadPage(page, activeFilters);
  }
}

searchForm.addEventListener("submit", (event) => {
  event.preventDefault();
  loadPage(1, readFilters());
});
previous.addEventListener("click", () => changePage(currentPage - 1));
next.addEventListener("click", () => changePage(currentPage + 1));
jumpForm.addEventListener("submit", (event) => {
  event.preventDefault();
  changePage(pageInput.valueAsNumber);
});
loadPage(1, readFilters());
