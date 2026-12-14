from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode

import certifi
from kivy.app import App
from kivy.lang import Builder
from kivy.network.urlrequest import UrlRequest
from kivy.properties import BooleanProperty, NumericProperty, StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.utils import platform

API_HOST = "10.0.2.2" if platform == "android" else "127.0.0.1"
API_URL = f"http://{API_HOST}:8000/api/earthquakes"
CLOUD_API_URL = "https://functions.yandexcloud.net/d4eo6njqnd7kb4lb1hla"
LOCAL_TIMEOUT = 3
CLOUD_TIMEOUT = 50
PAGE_SIZE = 10
DATE_FORMAT = "%d-%m-%Y"


class EventRow(BoxLayout):
    place = StringProperty()
    occurred = StringProperty()
    magnitude = StringProperty()


class EarthquakeApp(App):
    title = "Землетрясения"
    busy = BooleanProperty(False)
    status = StringProperty()
    count = NumericProperty(0)
    page = NumericProperty(0)
    pages = NumericProperty(0)
    strongest = StringProperty("—")
    strongest_place = StringProperty()
    event_range = StringProperty()
    using_cloud = False

    def build(self):
        view = Builder.load_file(str(Path(__file__).with_name("earthquakes.kv")))
        today = datetime.now(UTC).date()
        view.ids.start_date.text = (today - timedelta(days=6)).strftime(DATE_FORMAT)
        view.ids.end_date.text = today.strftime(DATE_FORMAT)
        return view

    def on_start(self):
        self.search()

    def search(self):
        fields = self.root.ids
        filters = {
            "start": fields.start_date.text.strip(),
            "end": fields.end_date.text.strip(),
            "min_magnitude": fields.magnitude.text.strip().replace(",", "."),
        }
        self.request_page(1, filters)

    def change_page(self, page):
        if 1 <= page <= self.pages and page != self.page:
            self.request_page(page, self.active_filters, scroll_to_results=True)

    def jump_to_page(self, picker):
        try:
            page = int(picker.ids.page_number.text.strip())
        except ValueError:
            page = 0
        if not 1 <= page <= self.pages:
            picker.ids.page_error.text = f"Введите номер от 1 до {self.pages}"
            return
        picker.dismiss()
        self.change_page(page)

    def request_page(self, page, filters, *, scroll_to_results=False):
        if self.busy:
            return
        self.pending_page = page
        self.pending_filters = filters
        self.scroll_to_results = scroll_to_results
        self.busy = True
        self.status = "Загружаем события…"
        self.pending_query = urlencode({**filters, "page": page, "page_size": PAGE_SIZE})
        self.send_request()

    def send_request(self):
        url = CLOUD_API_URL if self.using_cloud else API_URL
        timeout = CLOUD_TIMEOUT if self.using_cloud else LOCAL_TIMEOUT
        self.current_request = UrlRequest(
            f"{url}?{self.pending_query}",
            on_success=self.show_report,
            on_failure=self.handle_http_error,
            on_error=self.handle_unavailable,
            on_finish=self.finish,
            timeout=timeout,
            ca_file=certifi.where(),
        )

    def handle_http_error(self, request, result):
        if request.resp_status >= 500:
            self.handle_unavailable(request, result)
        else:
            self.show_error(request, result)

    def handle_unavailable(self, request, result):
        if self.using_cloud:
            self.show_error(request, result)
            return
        self.using_cloud = True
        self.status = "Локальный сервер недоступен. Запрашиваем данные из облака…"
        self.send_request()

    def show_report(self, request, report):
        try:
            count = report["count"]
            strongest = report["strongest"]
            rows = []
            for event in report["events"]:
                occurred = datetime.fromisoformat(event["occurred_at"]).astimezone(UTC)
                rows.append(EventRow(
                    place=event["place"],
                    occurred=f"{occurred:%d.%m.%Y · %H:%M} UTC",
                    magnitude=f"{event['magnitude']:g}",
                ))
            strongest_value = f"{strongest['magnitude']:g}" if strongest else "—"
            strongest_place = strongest["place"] if strongest else ""
            pages = (count + PAGE_SIZE - 1) // PAGE_SIZE
        except (KeyError, TypeError, ValueError, AttributeError):
            self.status = "Сервер вернул неожиданный ответ."
            return

        if pages and self.pending_page > pages:
            self.status = "Эта страница больше недоступна. Обновите результаты."
            return

        widgets = self.root.ids
        self.active_filters = self.pending_filters
        self.count = count
        self.pages = pages
        self.page = self.pending_page if pages else 0
        self.strongest = strongest_value
        self.strongest_place = strongest_place
        first = (self.page - 1) * PAGE_SIZE
        self.event_range = f"{first + 1}–{first + len(rows)} из {count:,}".replace(",", " ") if rows else ""
        widgets.events.clear_widgets()
        for row in rows:
            widgets.events.add_widget(row)
        if rows and self.scroll_to_results:
            widgets.scroll.scroll_to(widgets.results_heading, padding=12, animate=False)
        else:
            widgets.scroll.scroll_y = 1
        if rows:
            self.status = "Данные из облака." if self.using_cloud else ""
        else:
            self.status = "За выбранный период событий нет."

    def show_error(self, request, result):
        detail = result.get("detail") if isinstance(result, dict) else None
        if isinstance(detail, str):
            self.status = detail
        elif request.resp_status == 422:
            self.status = "Проверьте даты в формате ДД-ММ-ГГГГ и магнитуду от 0 до 10."
        elif self.using_cloud:
            self.status = "Не удалось получить данные из облака."
        else:
            self.status = "Не удалось получить данные."

    def finish(self, request):
        if request is self.current_request:
            self.busy = False


if __name__ == "__main__":
    EarthquakeApp().run()
