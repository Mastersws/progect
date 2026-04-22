import cloudscraper
from bs4 import BeautifulSoup
import json
import re
from datetime import datetime, timedelta
import random
import os
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


# ==========================================
# 1. Класс для управления товаром (Зубков Л.А.)
# ==========================================
class Product:
    def __init__(self, name, url):
        self.name = name
        self.url = url
        self.prices = []

    def add_price(self, price):
        self.prices.append({
            'price': price,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        })

    def generate_mock_history(self, current_price, months=6):
        """ Генерируем историю для демо (6 месяцев динамики) """
        if not self.prices:
            current_date = datetime.now()
            for i in range(months, 0, -1):
                past_date = current_date - timedelta(days=30 * i)
                volatility = current_price * random.uniform(-0.07, 0.07)
                historical_price = round(current_price + volatility, 2)

                self.prices.append({
                    'price': historical_price,
                    'timestamp': past_date.strftime('%Y-%m-%d %H:%M:%S')
                })


# ==========================================
# 2. Класс для работы с БД (Зубков Л.А.)
# ==========================================
class PriceStorage:
    def __init__(self, main_db='prices.json'):
        self.main_db = main_db
        self.data = {}

    def load_data(self):
        if os.path.exists(self.main_db):
            try:
                with open(self.main_db, 'r', encoding='utf-8') as f:
                    self.data = json.load(f)
            except Exception as e:
                print(f"[ОШИБКА БД]: {e}")
                self.data = {}

    def save_data(self):
        with open(self.main_db, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, ensure_ascii=False, indent=4)

    def add_product(self, product):
        if product.name not in self.data:
            self.data[product.name] = {'url': product.url, 'prices': []}

        # Добавляем только уникальные по времени записи
        existing_times = [p['timestamp'] for p in self.data[product.name]['prices']]
        for p in product.prices:
            if p['timestamp'] not in existing_times:
                self.data[product.name]['prices'].append(p)

        # Сортируем по времени (от старых к новым)
        self.data[product.name]['prices'].sort(key=lambda x: x['timestamp'])
        self.save_data()


# ==========================================
# 3. Класс для парсинга (Шаюк А.И.)
# ==========================================
class PriceParser:
    def __init__(self):
        self.scraper = cloudscraper.create_scraper(
            browser={'browser': 'chrome', 'platform': 'windows', 'desktop': True}
        )

    def parse_price(self, url):
        try:
            print("[СЕТЬ] Подключаемся к сайту (обходим защиту)...")
            res = self.scraper.get(url, timeout=10)
            soup = BeautifulSoup(res.text, 'html.parser')

            el = soup.find(class_=re.compile('price', re.IGNORECASE))
            if el:
                clean = re.sub(r'[^\d.]', '', el.text.replace(',', '.'))
                return float(clean) if clean else None
        except Exception as e:
            print(f"[ОШИБКА СЕТИ]: {e}")
        return None


# ==========================================
# 4. Класс для анализа изменений (Шаюк А.И.)
# ==========================================
class PriceAnalyzer:
    def __init__(self, storage, dynamics_db='monthly_dynamics.json'):
        self.storage = storage
        self.dynamics_db = dynamics_db

    def compare_prices(self, product_name):
        """ Сравнивает самую первую и самую последнюю цену """
        product_data = self.storage.data.get(product_name)
        if not product_data:
            return "Товар не найден в базе."

        prices = product_data['prices']
        if len(prices) < 2:
            return "Недостаточно данных для сравнения динамики."

        current = prices[-1]['price']
        oldest = prices[0]['price']
        difference = round(abs(current - oldest), 2)

        if current < oldest:
            return f"Цена УПАЛА на {difference} с момента начала наблюдений."
        elif current > oldest:
            return f"Цена ВЫРОСЛА на {difference} с момента начала наблюдений."
        else:
            return "Цена абсолютно стабильна."

    def export_monthly_dynamics(self):
        """ Группирует цены по месяцам и генерирует отчет """
        report = {}
        for name, info in self.storage.data.items():
            monthly_groups = {}
            for entry in info['prices']:
                # Берем только Год-Месяц (ГГГГ-ММ)
                month_key = entry['timestamp'][:7]
                if month_key not in monthly_groups:
                    monthly_groups[month_key] = []
                monthly_groups[month_key].append(entry['price'])

            # Считаем среднюю цену для каждого месяца
            report[name] = {
                month: round(sum(prices) / len(prices), 2)
                for month, prices in sorted(monthly_groups.items())
            }

        # Сохраняем и автоматически открываем файл
        with open(self.dynamics_db, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=4)

        print(f"[АНАЛИТИКА] Сгенерирован отчет по динамике!")
        os.startfile(self.dynamics_db)


# ==========================================
# Основной блок запуска
# ==========================================
def main():
    storage = PriceStorage()
    storage.load_data()
    parser = PriceParser()
    analyzer = PriceAnalyzer(storage)

    product_name = "Книга: A Light in the Attic"
    product_url = "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html"

    print(f"=== МОНИТОРИНГ: {product_name} ===")
    price = parser.parse_price(product_url)

    if price:
        print(f"[УСПЕХ] Текущая цена: {price}")
        prod = Product(product_name, product_url)
        prod.generate_mock_history(price)
        prod.add_price(price)

        # Сохраняем в базу
        storage.add_product(prod)

        # Проводим анализ
        print("\n=== ВЫВОДЫ АНАЛИЗАТОРА ===")
        print(analyzer.compare_prices(product_name))

        # Генерируем и открываем отчет
        analyzer.export_monthly_dynamics()


if __name__ == "__main__":
    main()