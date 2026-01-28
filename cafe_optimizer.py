import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import json
import os
import sqlite3

# Исправление: импортируем matplotlib ПЕРЕД настройкой бэкенда
import matplotlib
matplotlib.use('TkAgg')  # Используем TkAgg вместо Agg для интерактивности

import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

class CafeManager:
    def __init__(self):
        self.menu = {
            'Эспрессо': {'cost': 40, 'price': 120, 'category': 'кофе', 'elasticity': -1.8},
            'Капучино': {'cost': 50, 'price': 180, 'category': 'кофе', 'elasticity': -1.6},
            'Латте': {'cost': 55, 'price': 190, 'category': 'кофе', 'elasticity': -1.7},
            'Сэндвич': {'cost': 85, 'price': 220, 'category': 'еда', 'elasticity': -1.4},
            'Салат Цезарь': {'cost': 95, 'price': 280, 'category': 'еда', 'elasticity': -1.3},
            'Круассан': {'cost': 40, 'price': 140, 'category': 'выпечка', 'elasticity': -1.5},
            'Пирожное': {'cost': 55, 'price': 160, 'category': 'десерт', 'elasticity': -2.0},
            'Бизнес-ланч': {'cost': 150, 'price': 380, 'category': 'комплекс', 'elasticity': -1.1}
        }
        self.sales_data = None
        self.results = None
        self.history = []
        self.setup_database()
        self.load_menu_from_db()  # Загружаем меню из БД при запуске
    
    def setup_database(self):
        """Создание базы данных для истории изменений"""
        self.conn = sqlite3.connect('cafe_management.db')
        self.cursor = self.conn.cursor()
        
        # Таблица для меню
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS menu (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_name TEXT UNIQUE,
                cost REAL,
                price REAL,
                category TEXT,
                elasticity REAL,
                created_date TEXT,
                last_updated TEXT
            )
        ''')
        
        # Таблица для изменений цен
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS price_changes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT,
                product TEXT,
                old_price REAL,
                new_price REAL,
                change_percent REAL,
                action TEXT,
                user TEXT DEFAULT 'system'
            )
        ''')
        
        # Таблица для данных о продажах
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS sales_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT,
                product TEXT,
                category TEXT,
                cost REAL,
                price REAL,
                profit REAL,
                quantity INTEGER DEFAULT 1,
                timestamp TEXT,
                FOREIGN KEY (product) REFERENCES menu(product_name)
            )
        ''')
        
        # Таблица для анализа
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS analysis_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT,
                total_profit REAL,
                avg_daily_profit REAL,
                recommendations_count INTEGER,
                forecast_growth REAL,
                forecast_additional_monthly REAL
            )
        ''')
        
        # Таблица для настроек
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        ''')
        
        # Инициализация настроек
        default_settings = [
            ('default_analysis_days', '60'),
            ('price_change_threshold', '2.0'),  # Минимальное изменение цены для рекомендации
            ('forecast_coefficient', '0.7'),
            ('last_data_generation', ''),
            ('currency', '₽')
        ]
        
        self.cursor.executemany(
            'INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)',
            default_settings
        )
        
        # Инициализация меню в БД
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        for product, info in self.menu.items():
            self.cursor.execute('''
                INSERT OR IGNORE INTO menu (product_name, cost, price, category, elasticity, created_date, last_updated)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (product, info['cost'], info['price'], info['category'], 
                  info['elasticity'], current_time, current_time))
        
        self.conn.commit()
    
    def load_menu_from_db(self):
        """Загрузка меню из базы данных"""
        self.cursor.execute('SELECT product_name, cost, price, category, elasticity FROM menu')
        rows = self.cursor.fetchall()
        
        if rows:
            self.menu = {}
            for row in rows:
                product_name, cost, price, category, elasticity = row
                self.menu[product_name] = {
                    'cost': cost,
                    'price': price,
                    'category': category,
                    'elasticity': elasticity
                }
    
    def save_menu_to_db(self, product=None):
        """Сохранение меню в базу данных"""
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        if product and product in self.menu:
            # Обновляем конкретный продукт
            info = self.menu[product]
            self.cursor.execute('''
                UPDATE menu 
                SET cost = ?, price = ?, category = ?, elasticity = ?, last_updated = ?
                WHERE product_name = ?
            ''', (info['cost'], info['price'], info['category'], 
                  info['elasticity'], current_time, product))
        else:
            # Обновляем все меню
            for product_name, info in self.menu.items():
                self.cursor.execute('''
                    UPDATE menu 
                    SET cost = ?, price = ?, category = ?, elasticity = ?, last_updated = ?
                    WHERE product_name = ?
                ''', (info['cost'], info['price'], info['category'], 
                      info['elasticity'], current_time, product_name))
        
        self.conn.commit()
    
    def save_price_change(self, product, old_price, new_price, action, user='system'):
        """Сохранение изменения цены в базу данных"""
        change_percent = ((new_price - old_price) / old_price) * 100
        
        # Обновляем цену в меню
        if product in self.menu:
            self.menu[product]['price'] = new_price
            self.save_menu_to_db(product)
        
        # Сохраняем историю изменения
        self.cursor.execute('''
            INSERT INTO price_changes (date, product, old_price, new_price, change_percent, action, user)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), 
              product, old_price, new_price, change_percent, action, user))
        
        self.conn.commit()
        return change_percent
    
    def get_price_history(self, product=None, limit=100):
        """Получение истории изменений цен"""
        if product:
            self.cursor.execute('''
                SELECT date, product, old_price, new_price, change_percent, action, user
                FROM price_changes 
                WHERE product = ? 
                ORDER BY date DESC
                LIMIT ?
            ''', (product, limit))
        else:
            self.cursor.execute('''
                SELECT date, product, old_price, new_price, change_percent, action, user
                FROM price_changes 
                ORDER BY date DESC
                LIMIT ?
            ''', (limit,))
        return self.cursor.fetchall()
    
    def save_analysis_results(self, results):
        """Сохранение результатов анализа в базу данных"""
        if not results:
            return
        
        self.cursor.execute('''
            INSERT INTO analysis_history 
            (date, total_profit, avg_daily_profit, recommendations_count, forecast_growth, forecast_additional_monthly)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            results['total_profit'],
            results['avg_daily_profit'],
            len(results['price_optimization']),
            results['forecast']['growth_%'],
            results['forecast']['additional_monthly']
        ))
        
        # Сохраняем время последней генерации данных
        self.cursor.execute('''
            INSERT OR REPLACE INTO settings (key, value)
            VALUES ('last_data_generation', ?)
        ''', (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),))
        
        self.conn.commit()
    
    def get_analysis_history(self, limit=10):
        """Получение истории анализов"""
        self.cursor.execute('''
            SELECT date, total_profit, avg_daily_profit, recommendations_count, forecast_growth, forecast_additional_monthly
            FROM analysis_history 
            ORDER BY date DESC
            LIMIT ?
        ''', (limit,))
        return self.cursor.fetchall()
    
    def get_statistics(self):
        """Получение статистики"""
        stats = {}
        
        # Общая статистика по продажам
        self.cursor.execute('''
            SELECT 
                COUNT(*) as total_sales,
                SUM(profit) as total_profit,
                AVG(profit) as avg_profit,
                COUNT(DISTINCT date) as days_count
            FROM sales_data
        ''')
        row = self.cursor.fetchone()
        if row:
            stats['total_sales'] = row[0]
            stats['total_profit'] = row[1] if row[1] else 0
            stats['avg_profit'] = row[2] if row[2] else 0
            stats['days_count'] = row[3]
        
        # Статистика по продуктам
        self.cursor.execute('''
            SELECT 
                product,
                COUNT(*) as sales_count,
                SUM(profit) as product_profit,
                AVG(profit) as avg_product_profit
            FROM sales_data
            GROUP BY product
            ORDER BY product_profit DESC
        ''')
        stats['product_stats'] = self.cursor.fetchall()
        
        # Статистика по дням недели
        self.cursor.execute('''
            SELECT 
                strftime('%w', date) as day_of_week,
                COUNT(*) as sales_count,
                SUM(profit) as day_profit,
                AVG(profit) as avg_day_profit
            FROM sales_data
            GROUP BY day_of_week
            ORDER BY day_profit DESC
        ''')
        stats['day_stats'] = self.cursor.fetchall()
        
        return stats
    
    def get_all_sales_data(self, limit=1000):
        """Получение всех данных о продажах"""
        self.cursor.execute(f'''
            SELECT 
                id,
                date,
                product,
                category,
                cost,
                price,
                profit,
                quantity,
                timestamp
            FROM sales_data 
            ORDER BY date DESC, id DESC
            LIMIT {limit}
        ''')
        return self.cursor.fetchall()
    
    def clear_sales_data(self):
        """Очистка данных о продажах"""
        self.cursor.execute('DELETE FROM sales_data')
        self.conn.commit()
        self.sales_data = None
    
    def generate_sales_data(self, days=60):
        """Генерация данных о продажах с учетом текущих цен"""
        # Очищаем старые данные
        self.clear_sales_data()
        
        dates = pd.date_range(start='2024-01-01', periods=days, freq='D')
        all_data = []
        
        for date in dates:
            # Количество клиентов зависит от дня недели
            day_of_week = date.weekday()
            if day_of_week < 5:  # Будни
                customers = np.random.randint(60, 120)
            else:  # Выходные
                customers = np.random.randint(40, 90)
            
            for _ in range(customers):
                # Выбор продукта с разными вероятностями
                products = list(self.menu.keys())
                probabilities = [0.2 if self.menu[p]['category'] == 'кофе' else 0.1 for p in products]
                probabilities = [p/sum(probabilities) for p in probabilities]
                
                product = np.random.choice(products, p=probabilities)
                item = self.menu[product]
                
                # Количество (может быть больше 1)
                quantity = np.random.choice([1, 1, 1, 2, 3], p=[0.7, 0.15, 0.1, 0.03, 0.02])
                
                # Сохраняем в базу данных
                self.cursor.execute('''
                    INSERT INTO sales_data (date, product, category, cost, price, profit, quantity, timestamp)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    date.strftime("%Y-%m-%d"), 
                    product, 
                    item['category'], 
                    item['cost'], 
                    item['price'], 
                    (item['price'] - item['cost']) * quantity,
                    quantity,
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                ))
                
                all_data.append({
                    'Дата': date,
                    'Продукт': product,
                    'Категория': item['category'],
                    'Себестоимость': item['cost'],
                    'Цена': item['price'],
                    'Прибыль': (item['price'] - item['cost']) * quantity,
                    'Количество': quantity
                })
        
        self.conn.commit()
        self.sales_data = pd.DataFrame(all_data)
        return self.sales_data
    
    def analyze(self):
        """Анализ данных и оптимизация цен"""
        if self.sales_data is None or len(self.sales_data) == 0:
            return None
        
        # Получаем настройки
        self.cursor.execute('SELECT value FROM settings WHERE key = "price_change_threshold"')
        threshold_row = self.cursor.fetchone()
        price_change_threshold = float(threshold_row[0]) if threshold_row else 2.0
        
        # Базовый анализ
        daily_profit = self.sales_data.groupby('Дата')['Прибыль'].sum()
        total_profit = daily_profit.sum()
        avg_daily_profit = daily_profit.mean()
        
        # Анализ по продуктам
        product_analysis = self.sales_data.groupby('Продукт').agg({
            'Прибыль': ['sum', 'mean', 'count'],
            'Цена': 'mean',
            'Себестоимость': 'mean',
            'Количество': 'sum'
        }).reset_index()
        
        product_analysis.columns = ['Продукт', 'Общая прибыль', 'Ср. прибыль', 'Кол-во продаж', 'Ср. цена', 'Ср. себестоимость', 'Общее количество']
        product_analysis['Маржа %'] = ((product_analysis['Ср. цена'] - product_analysis['Ср. себестоимость']) / 
                                       product_analysis['Ср. цена'] * 100).round(1)
        
        # Оптимизация цен с использованием эластичности спроса
        optimization = []
        for product, info in self.menu.items():
            product_sales = self.sales_data[self.sales_data['Продукт'] == product]
            if len(product_sales) == 0:
                continue
            
            current_price = info['price']
            cost = info['cost']
            elasticity = info['elasticity']
            avg_sales = len(product_sales) / self.sales_data['Дата'].nunique()
            
            # Ищем оптимальную цену
            best_price = current_price
            best_profit = 0
            best_change = 0
            
            for change in [-0.15, -0.10, -0.05, 0, 0.05, 0.10, 0.15]:
                new_price = current_price * (1 + change)
                demand_change = elasticity * change
                new_sales = avg_sales * (1 + demand_change)
                profit_per_unit = new_price - cost
                total_profit = new_sales * profit_per_unit
                
                if total_profit > best_profit:
                    best_profit = total_profit
                    best_price = new_price
                    best_change = change
            
            current_profit_per_unit = current_price - cost
            current_total_profit = avg_sales * current_profit_per_unit
            
            profit_increase = ((best_profit - current_total_profit) / current_total_profit * 100) if current_total_profit > 0 else 0
            
            # Добавляем рекомендацию только если изменение значительное
            if abs(best_change * 100) >= price_change_threshold:
                optimization.append({
                    'Продукт': product,
                    'Текущая цена': round(current_price, 2),
                    'Оптимальная цена': round(best_price, 2),
                    'Изменение %': round(best_change * 100, 1),
                    'Себестоимость': cost,
                    'Рост прибыли %': round(profit_increase, 1),
                    'Категория': info['category']
                })
        
        # Прогноз
        if len(optimization) > 0:
            total_increase = sum(item['Рост прибыли %'] for item in optimization) / len(optimization)
        else:
            total_increase = 0
        
        forecast_profit = avg_daily_profit * (1 + total_increase / 100 * 0.7)  # Коэффициент 0.7 для реалистичности
        
        self.results = {
            'daily_profit': daily_profit,
            'total_profit': total_profit,
            'avg_daily_profit': avg_daily_profit,
            'product_analysis': product_analysis,
            'price_optimization': pd.DataFrame(optimization),
            'forecast': {
                'current_profit': avg_daily_profit,
                'forecast_profit': forecast_profit,
                'growth_%': round(((forecast_profit - avg_daily_profit) / avg_daily_profit * 100), 1) if avg_daily_profit > 0 else 0,
                'additional_daily': forecast_profit - avg_daily_profit,
                'additional_monthly': (forecast_profit - avg_daily_profit) * 30
            }
        }
        
        # Сохраняем результаты анализа
        self.save_analysis_results(self.results)
        
        return self.results

class AdvancedCafeApp:
    def __init__(self):
        self.manager = CafeManager()
        self.root = tk.Tk()
        self.root.title("Оптимизация прибыли кафе")
        self.root.geometry("1200x800")
        
        # Настройка стилей
        self.setup_styles()
        self.setup_ui()
        
    def setup_styles(self):
        """Настройка стилей интерфейса"""
        style = ttk.Style()
        style.theme_use('clam')
        
        # Цветовая схема
        self.colors = {
            'primary': '#667eea',
            'secondary': '#764ba2',
            'success': '#2ecc71',
            'info': '#3498db',
            'warning': '#f39c12',
            'danger': '#e74c3c',
            'light': '#f8f9fa',
            'dark': '#343a40'
        }
        
    def setup_ui(self):
        """Настройка пользовательского интерфейса"""
        # Заголовок
        header_frame = tk.Frame(self.root, bg=self.colors['primary'], height=80)
        header_frame.pack(fill='x')
        header_frame.pack_propagate(False)
        
        title_label = tk.Label(header_frame, 
                              text="Оптимизация прибыли кафе",
                              font=('Arial', 20, 'bold'),
                              bg=self.colors['primary'],
                              fg='white')
        title_label.pack(expand=True, pady=(10, 0))
        
        subtitle_label = tk.Label(header_frame,
                                 text="Анализ продаж, оптимизация цен и прогнозирование",
                                 font=('Arial', 10),
                                 bg=self.colors['primary'],
                                 fg='white')
        subtitle_label.pack(pady=(0, 10))
        
        # Основной контейнер
        main_container = ttk.Frame(self.root)
        main_container.pack(fill='both', expand=True, padx=15, pady=15)
        
        # Левая панель (управление и меню)
        left_panel = ttk.Frame(main_container, width=300)
        left_panel.pack(side='left', fill='y')
        left_panel.pack_propagate(False)
        
        # Правая панель (результаты и графика)
        right_panel = ttk.Frame(main_container)
        right_panel.pack(side='right', fill='both', expand=True, padx=(15, 0))
        
        # === Левая панель ===
        # Управление анализом
        control_frame = ttk.LabelFrame(left_panel, text="⚙️ Управление анализом", padding=15)
        control_frame.pack(fill='x', pady=(0, 15))
        
        # Дни анализа
        ttk.Label(control_frame, text="Период анализа:").pack(anchor='w', pady=(0, 5))
        
        days_frame = ttk.Frame(control_frame)
        days_frame.pack(fill='x', pady=(0, 10))
        
        self.days_var = tk.IntVar(value=60)
        self.days_slider = ttk.Scale(days_frame, from_=30, to=180, 
                                    variable=self.days_var, orient='horizontal',
                                    length=200)
        self.days_slider.pack(side='left', padx=(0, 10))
        
        self.days_label = ttk.Label(days_frame, text="60 дней", width=8)
        self.days_label.pack(side='right')
        
        self.days_slider.configure(command=self.update_days_label)
        
        # Кнопки управления
        self.generate_btn = ttk.Button(control_frame,
                                      text="🔄 Сгенерировать данные",
                                      command=self.generate_data)
        self.generate_btn.pack(fill='x', pady=5)
        
        self.analyze_btn = ttk.Button(control_frame,
                                     text="📈 Запустить анализ",
                                     command=self.analyze_data,
                                     state='disabled')
        self.analyze_btn.pack(fill='x', pady=5)
        
        # Кнопка просмотра данных
        ttk.Button(control_frame,
                  text="📋 Просмотр данных",
                  command=self.show_sales_data_window).pack(fill='x', pady=5)
        
        # Кнопка статистики
        ttk.Button(control_frame,
                  text="📊 Статистика БД",
                  command=self.show_database_stats).pack(fill='x', pady=5)
        
        # Текущее меню
        menu_frame = ttk.LabelFrame(left_panel, text="🛒 Текущее меню", padding=10)
        menu_frame.pack(fill='both', expand=True)
        
        # TreeView для меню
        columns = ('Продукт', 'Цена', 'Маржа %', 'Категория')
        self.menu_tree = ttk.Treeview(menu_frame, columns=columns, show='headings', height=12)
        
        for col in columns:
            self.menu_tree.heading(col, text=col)
            self.menu_tree.column(col, width=70)
        
        # Полоса прокрутки
        scrollbar = ttk.Scrollbar(menu_frame, orient='vertical', command=self.menu_tree.yview)
        self.menu_tree.configure(yscrollcommand=scrollbar.set)
        
        self.menu_tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')
        
        # Кнопки управления меню
        menu_btn_frame = ttk.Frame(menu_frame)
        menu_btn_frame.pack(fill='x', pady=(10, 0))
        
        ttk.Button(menu_btn_frame, text="✏️ Изменить цену",
                  command=self.edit_price).pack(side='left', padx=2)
        
        ttk.Button(menu_btn_frame, text="📊 История",
                  command=self.show_price_history).pack(side='right', padx=2)
        
        # === Правая панель ===
        # Создаем Notebook (вкладки)
        self.notebook = ttk.Notebook(right_panel)
        self.notebook.pack(fill='both', expand=True)
        
        # Вкладка 1: Результаты анализа
        self.results_tab = self.create_results_tab()
        self.notebook.add(self.results_tab, text="📊 Результаты")
        
        # Вкладка 2: Графики
        self.charts_tab = self.create_charts_tab()
        self.notebook.add(self.charts_tab, text="📈 Графики")
        
        # Вкладка 3: Подробный анализ
        self.details_tab = self.create_details_tab()
        self.notebook.add(self.details_tab, text="🔍 Подробности")
        
        # Вкладка 4: Рекомендации
        self.recommendations_tab = self.create_recommendations_tab()
        self.notebook.add(self.recommendations_tab, text="🎯 Рекомендации")
        
        # Вкладка 5: База данных
        self.database_tab = self.create_database_tab()
        self.notebook.add(self.database_tab, text="💾 База данных")
        
        # Статус бар
        self.status_bar = ttk.Label(self.root, 
                                   text="✅ Готов к работе",
                                   relief='sunken',
                                   anchor='w',
                                   padding=(10, 5))
        self.status_bar.pack(side='bottom', fill='x')
        
        # Инициализация
        self.update_menu_display()
    
    def show_sales_data_window(self):
        """Окно для просмотра всех данных о продажах"""
        # Создаем окно
        sales_window = tk.Toplevel(self.root)
        sales_window.title("📋 Все данные о продажах")
        sales_window.geometry("1300x700")
        
        # Получаем все данные из базы
        sales_data = self.manager.get_all_sales_data(limit=5000)
        
        if not sales_data:
            ttk.Label(sales_window, 
                     text="❌ Нет данных о продажах.\n\nСначала сгенерируйте данные через меню управления.",
                     font=('Arial', 12), justify='center').pack(expand=True, pady=50)
            return
        
        # Заголовок с количеством записей и статистикой
        header_frame = ttk.Frame(sales_window)
        header_frame.pack(fill='x', padx=10, pady=10)
        
        # Левая часть заголовка - информация
        info_frame = ttk.Frame(header_frame)
        info_frame.pack(side='left', fill='y')
        
        # Общая статистика
        total_records = len(sales_data)
        total_profit = sum(row[6] for row in sales_data)
        total_quantity = sum(row[7] for row in sales_data)
        
        ttk.Label(info_frame, 
                 text=f"📊 Всего записей: {total_records:,}",
                 font=('Arial', 11, 'bold')).pack(anchor='w')
        
        ttk.Label(info_frame, 
                 text=f"💰 Общая прибыль: {total_profit:,.0f} ₽",
                 font=('Arial', 11, 'bold')).pack(anchor='w')
        
        ttk.Label(info_frame, 
                 text=f"🛒 Общее количество: {total_quantity:,} шт",
                 font=('Arial', 11, 'bold')).pack(anchor='w')
        
        # Правая часть заголовка - кнопки
        buttons_frame = ttk.Frame(header_frame)
        buttons_frame.pack(side='right', fill='y')
        
        ttk.Button(buttons_frame, text="🔄 Обновить",
                  command=lambda: self.refresh_sales_window(sales_window)).pack(side='left', padx=5)
        
        ttk.Button(buttons_frame, text="💾 Экспорт в CSV",
                  command=lambda: self.export_sales_to_csv(sales_data)).pack(side='left', padx=5)
        
        ttk.Button(buttons_frame, text="❌ Закрыть",
                  command=sales_window.destroy).pack(side='left', padx=5)
        
        # Фильтры
        filter_frame = ttk.Frame(sales_window)
        filter_frame.pack(fill='x', padx=10, pady=(0, 10))
        
        ttk.Label(filter_frame, text="🔍 Фильтр по продукту:").pack(side='left', padx=5)
        
        self.product_filter_var = tk.StringVar()
        product_filter_entry = ttk.Entry(filter_frame, textvariable=self.product_filter_var, width=20)
        product_filter_entry.pack(side='left', padx=5)
        
        ttk.Button(filter_frame, text="Применить фильтр",
                  command=lambda: self.filter_sales_data(sales_window)).pack(side='left', padx=5)
        
        ttk.Button(filter_frame, text="Сбросить фильтр",
                  command=lambda: self.reset_sales_filter(sales_window)).pack(side='left', padx=5)
        
        # TreeView для отображения данных
        columns = ('ID', 'Дата', 'Продукт', 'Категория', 'Себестоимость', 'Цена', 
                  'Прибыль', 'Количество', 'Время создания')
        
        self.sales_tree = ttk.Treeview(sales_window, columns=columns, show='headings', height=25)
        
        # Настройка заголовков и ширины колонок
        col_widths = {
            'ID': 50,
            'Дата': 90,
            'Продукт': 120,
            'Категория': 100,
            'Себестоимость': 100,
            'Цена': 80,
            'Прибыль': 100,
            'Количество': 90,
            'Время создания': 150
        }
        
        for col in columns:
            self.sales_tree.heading(col, text=col)
            self.sales_tree.column(col, width=col_widths.get(col, 100))
        
        # Полосы прокрутки
        v_scrollbar = ttk.Scrollbar(sales_window, orient='vertical', command=self.sales_tree.yview)
        h_scrollbar = ttk.Scrollbar(sales_window, orient='horizontal', command=self.sales_tree.xview)
        self.sales_tree.configure(yscrollcommand=v_scrollbar.set, xscrollcommand=h_scrollbar.set)
        
        # Размещение элементов
        self.sales_tree.pack(side='left', fill='both', expand=True, padx=(10, 0), pady=(0, 10))
        v_scrollbar.pack(side='right', fill='y', pady=(0, 10))
        h_scrollbar.pack(side='bottom', fill='x', padx=(10, 10))
        
        # Заполняем данные
        self.populate_sales_tree(sales_data)
        
        # Настройка контекстного меню
        self.setup_sales_context_menu()
        
        # Обновляем окно при изменении размера
        sales_window.bind('<Configure>', lambda e: self.resize_sales_columns())
    
    def populate_sales_tree(self, sales_data):
        """Заполнение TreeView данными о продажах"""
        # Очищаем TreeView
        for item in self.sales_tree.get_children():
            self.sales_tree.delete(item)
        
        # Заполняем данными
        for row in sales_data:
            # Форматируем значения
            formatted_row = (
                row[0],  # ID
                row[1],  # Дата
                row[2],  # Продукт
                row[3],  # Категория
                f"{row[4]:.0f} ₽",  # Себестоимость
                f"{row[5]:.0f} ₽",  # Цена
                f"{row[6]:.0f} ₽",  # Прибыль
                f"{row[7]:,}",  # Количество
                row[8]  # Время создания
            )
            
            # Вставляем данные
            item_id = self.sales_tree.insert('', 'end', values=formatted_row)
            
            # Добавляем цветовое кодирование для высокой прибыли
            if row[6] > 500:
                self.sales_tree.item(item_id, tags=('high_profit',))
            elif row[6] < 100:
                self.sales_tree.item(item_id, tags=('low_profit',))
        
        # Настраиваем теги для цветов
        self.sales_tree.tag_configure('high_profit', background='#d4edda')
        self.sales_tree.tag_configure('low_profit', background='#f8d7da')
    
    def refresh_sales_window(self, sales_window):
        """Обновление окна с данными о продажах"""
        # Закрываем текущее окно
        sales_window.destroy()
        # Открываем новое
        self.show_sales_data_window()
    
    def filter_sales_data(self, sales_window):
        """Фильтрация данных о продажах"""
        filter_text = self.product_filter_var.get().strip().lower()
        
        if not filter_text:
            self.reset_sales_filter(sales_window)
            return
        
        # Получаем все данные
        all_data = self.manager.get_all_sales_data(limit=5000)
        
        # Фильтруем данные
        filtered_data = []
        for row in all_data:
            product_name = row[2].lower()
            if filter_text in product_name:
                filtered_data.append(row)
        
        if not filtered_data:
            messagebox.showinfo("Фильтр", f"Нет данных по запросу: {filter_text}")
            return
        
        # Очищаем и заполняем TreeView
        self.populate_sales_tree(filtered_data)
        
        # Обновляем статистику в заголовке
        total_records = len(filtered_data)
        total_profit = sum(row[6] for row in filtered_data)
        
        # Находим и обновляем заголовок
        for widget in sales_window.winfo_children():
            if isinstance(widget, ttk.Frame):
                for child in widget.winfo_children():
                    if isinstance(child, ttk.Frame):
                        for label in child.winfo_children():
                            if isinstance(label, ttk.Label):
                                text = label.cget("text")
                                if "📊 Всего записей:" in text:
                                    label.config(text=f"📊 Всего записей: {total_records:,} (фильтр: '{filter_text}')")
                                elif "💰 Общая прибыль:" in text:
                                    label.config(text=f"💰 Общая прибыль: {total_profit:,.0f} ₽")
    
    def reset_sales_filter(self, sales_window):
        """Сброс фильтра"""
        self.product_filter_var.set("")
        self.refresh_sales_window(sales_window)
    
    def export_sales_to_csv(self, sales_data):
        """Экспорт данных о продажах в CSV"""
        if not sales_data:
            messagebox.showwarning("Экспорт", "Нет данных для экспорта")
            return
        
        try:
            # Создаем DataFrame
            df = pd.DataFrame(sales_data, columns=[
                'ID', 'Дата', 'Продукт', 'Категория', 'Себестоимость', 
                'Цена', 'Прибыль', 'Количество', 'Время создания'
            ])
            
            # Формируем имя файла
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"cafe_sales_data_{timestamp}.csv"
            
            # Сохраняем в CSV
            df.to_csv(filename, index=False, encoding='utf-8-sig')
            
            messagebox.showinfo("Успех", 
                              f"✅ Данные успешно экспортированы!\n\n"
                              f"📄 Файл: {filename}\n"
                              f"📊 Записей: {len(df):,}\n"
                              f"💾 Размер: {os.path.getsize(filename) / 1024:.1f} КБ")
        except Exception as e:
            messagebox.showerror("Ошибка", f"❌ Ошибка при экспорте: {str(e)}")
    
    def setup_sales_context_menu(self):
        """Настройка контекстного меню для данных о продажах"""
        self.sales_context_menu = tk.Menu(self.root, tearoff=0)
        self.sales_context_menu.add_command(
            label="📋 Копировать данные",
            command=self.copy_sales_data
        )
        self.sales_context_menu.add_separator()
        self.sales_context_menu.add_command(
            label="📊 Статистика по строке",
            command=self.show_sales_row_stats
        )
        
        # Привязываем контекстное меню
        self.sales_tree.bind('<Button-3>', self.show_sales_context_menu)
    
    def show_sales_context_menu(self, event):
        """Показ контекстного меню для данных о продажах"""
        try:
            # Выбираем строку под курсором
            item = self.sales_tree.identify_row(event.y)
            if item:
                self.sales_tree.selection_set(item)
                self.sales_context_menu.post(event.x_root, event.y_root)
        except:
            pass
    
    def copy_sales_data(self):
        """Копирование данных о продажах в буфер обмена"""
        selected_item = self.sales_tree.selection()
        if not selected_item:
            return
        
        item = self.sales_tree.item(selected_item[0])
        values = item['values']
        
        # Формируем текст для копирования
        text_to_copy = " | ".join(str(v) for v in values)
        
        # Копируем в буфер обмена
        self.root.clipboard_clear()
        self.root.clipboard_append(text_to_copy)
        
        # Краткое сообщение
        self.status_bar.config(text="✅ Данные скопированы в буфер обмена")
    
    def show_sales_row_stats(self):
        """Показать статистику по выбранной строке"""
        selected_item = self.sales_tree.selection()
        if not selected_item:
            return
        
        item = self.sales_tree.item(selected_item[0])
        values = item['values']
        
        stats_text = f"""
        📊 Статистика по продаже:
        
        ID: {values[0]}
        Дата: {values[1]}
        Продукт: {values[2]}
        Категория: {values[3]}
        Себестоимость: {values[4]}
        Цена продажи: {values[5]}
        Прибыль: {values[6]}
        Количество: {values[7]}
        Маржа: {(float(values[6].replace(' ₽', '').replace(',', '')) / 
                float(values[5].replace(' ₽', '').replace(',', '')) * 100):.1f}%
        """
        
        messagebox.showinfo("Статистика продажи", stats_text)
    
    def resize_sales_columns(self):
        """Автоматическое изменение ширины колонок"""
        for col in self.sales_tree['columns']:
            self.sales_tree.column(col, width=tk.font.Font().measure(col) + 20)
    
    def create_results_tab(self):
        """Создание вкладки с результатами"""
        frame = ttk.Frame(self.notebook)
        
        # Метрики
        metrics_frame = ttk.LabelFrame(frame, text="📈 Ключевые метрики", padding=15)
        metrics_frame.pack(fill='x', padx=10, pady=10)
        
        # 4 основные метрики
        self.metrics = []
        metrics_data = [
            ("Общая прибыль", "total_profit", "₽"),
            ("Ср. прибыль в день", "avg_daily", "₽/день"),
            ("Прогноз роста", "growth", "%"),
            ("Доп. прибыль в месяц", "additional", "₽")
        ]
        
        for i, (title, key, unit) in enumerate(metrics_data):
            metric_frame = ttk.Frame(metrics_frame, relief='solid', borderwidth=1)
            metric_frame.grid(row=0, column=i, padx=10, pady=10, sticky='nsew')
            
            # Заголовок
            ttk.Label(metric_frame, text=title, 
                     font=('Arial', 10, 'bold')).pack(pady=(10, 5))
            
            # Значение
            value_label = ttk.Label(metric_frame, text="0", 
                                   font=('Arial', 18, 'bold'),
                                   foreground='#2c3e50')
            value_label.pack()
            
            # Единица измерения
            ttk.Label(metric_frame, text=unit, 
                     font=('Arial', 9),
                     foreground='#7f8c8d').pack(pady=(0, 10))
            
            self.metrics.append((key, value_label))
            metrics_frame.columnconfigure(i, weight=1)
        
        # Быстрые рекомендации
        quick_rec_frame = ttk.LabelFrame(frame, text="🚀 Быстрые действия", padding=15)
        quick_rec_frame.pack(fill='x', padx=10, pady=10)
        
        self.quick_rec_text = tk.Text(quick_rec_frame, height=6, font=('Arial', 10))
        self.quick_rec_text.pack(fill='both', expand=True)
        
        # Кнопка применения рекомендаций
        self.apply_rec_btn = ttk.Button(quick_rec_frame,
                                       text="💾 Применить рекомендации",
                                       command=self.apply_recommendations,
                                       state='disabled')
        self.apply_rec_btn.pack(pady=(10, 0))
        
        return frame
    
    def create_charts_tab(self):
        """Создание вкладки с графиками"""
        frame = ttk.Frame(self.notebook)
        
        # Фрейм для графиков
        self.charts_frame = ttk.Frame(frame)
        self.charts_frame.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Показываем заглушку
        ttk.Label(self.charts_frame, text="📊 Графики появятся после анализа данных",
                 font=('Arial', 12)).pack(expand=True)
        
        return frame
    
    def create_details_tab(self):
        """Создание вкладки с подробным анализом"""
        frame = ttk.Frame(self.notebook)
        
        # TreeView для детального анализа
        columns = ('Продукт', 'Кол-во продаж', 'Общая прибыль', 'Ср. прибыль', 'Маржа %', 'Категория')
        self.details_tree = ttk.Treeview(frame, columns=columns, show='headings', height=15)
        
        for col in columns:
            self.details_tree.heading(col, text=col)
            self.details_tree.column(col, width=100)
        
        # Полоса прокрутки
        scrollbar = ttk.Scrollbar(frame, orient='vertical', command=self.details_tree.yview)
        self.details_tree.configure(yscrollcommand=scrollbar.set)
        
        self.details_tree.pack(side='left', fill='both', expand=True, padx=10, pady=10)
        scrollbar.pack(side='right', fill='y')
        
        return frame
    
    def create_recommendations_tab(self):
        """Создание вкладки с рекомендациями"""
        frame = ttk.Frame(self.notebook)
        
        # TreeView для рекомендаций
        columns = ('Продукт', 'Текущая цена', 'Оптимальная цена', 'Изменение %', 'Рост прибыли %', 'Действие')
        self.rec_tree = ttk.Treeview(frame, columns=columns, show='headings', height=15)
        
        for col in columns:
            self.rec_tree.heading(col, text=col)
            self.rec_tree.column(col, width=100)
        
        # Полоса прокрутки
        scrollbar = ttk.Scrollbar(frame, orient='vertical', command=self.rec_tree.yview)
        self.rec_tree.configure(yscrollcommand=scrollbar.set)
        
        self.rec_tree.pack(side='left', fill='both', expand=True, padx=10, pady=10)
        scrollbar.pack(side='right', fill='y')
        
        return frame
    
    def create_database_tab(self):
        """Создание вкладки с информацией о базе данных"""
        frame = ttk.Frame(self.notebook)
        
        # Основная информация о БД
        info_frame = ttk.LabelFrame(frame, text="📊 Информация о базе данных", padding=15)
        info_frame.pack(fill='x', padx=10, pady=10)
        
        # Таблицы
        tables_frame = ttk.LabelFrame(frame, text="📋 Таблицы в базе данных", padding=15)
        tables_frame.pack(fill='both', expand=True, padx=10, pady=10)
        
        # TreeView для таблиц
        columns = ('Таблица', 'Записей', 'Описание')
        self.db_tables_tree = ttk.Treeview(tables_frame, columns=columns, show='headings', height=8)
        
        for col in columns:
            self.db_tables_tree.heading(col, text=col)
            self.db_tables_tree.column(col, width=150)
        
        # Описания таблиц
        tables_info = [
            ('menu', 'Продукты меню с ценами и категориями'),
            ('price_changes', 'История изменений цен'),
            ('sales_data', 'Данные о продажах'),
            ('analysis_history', 'История анализов'),
            ('settings', 'Настройки системы')
        ]
        
        for table, description in tables_info:
            self.db_tables_tree.insert('', 'end', values=(table, '...', description))
        
        # Полоса прокрутки
        scrollbar = ttk.Scrollbar(tables_frame, orient='vertical', command=self.db_tables_tree.yview)
        self.db_tables_tree.configure(yscrollcommand=scrollbar.set)
        
        self.db_tables_tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')
        
        # Кнопки управления БД
        db_buttons_frame = ttk.Frame(frame)
        db_buttons_frame.pack(fill='x', padx=10, pady=10)
        
        ttk.Button(db_buttons_frame, text="🔄 Обновить статистику",
                  command=self.update_db_stats).pack(side='left', padx=5)
        
        ttk.Button(db_buttons_frame, text="📋 Просмотр всех данных",
                  command=self.show_sales_data_window).pack(side='left', padx=5)
        
        ttk.Button(db_buttons_frame, text="🧹 Очистить данные продаж",
                  command=self.clear_sales_data).pack(side='right', padx=5)
        
        return frame
    
    def update_days_label(self, value):
        """Обновление метки дней"""
        days = int(float(value))
        self.days_label.config(text=f"{days} дней")
    
    def update_menu_display(self):
        """Обновление отображения меню"""
        # Очищаем TreeView
        for item in self.menu_tree.get_children():
            self.menu_tree.delete(item)
        
        # Заполняем данными
        for product, info in self.manager.menu.items():
            profit = info['price'] - info['cost']
            margin = (profit / info['price']) * 100
            
            self.menu_tree.insert('', 'end', values=(
                product,
                f"{info['price']:.0f} ₽",
                f"{margin:.1f}%",
                info['category']
            ))
    
    def generate_data(self):
        """Генерация данных о продажах"""
        self.status_bar.config(text="🔄 Генерация данных о продажах...")
        self.root.update()
        
        try:
            days = self.days_var.get()
            self.manager.generate_sales_data(days)
            
            records = len(self.manager.sales_data)
            self.status_bar.config(text=f"✅ Данные сгенерированы: {records:,} записей")
            self.analyze_btn.config(state='normal')
            
            messagebox.showinfo("Успех", 
                              f"✅ Данные успешно сгенерированы!\n\n"
                              f"📊 Записей: {records:,}\n"
                              f"📅 Период: {self.manager.sales_data['Дата'].min().date()} - "
                              f"{self.manager.sales_data['Дата'].max().date()}\n"
                              f"💰 Средняя дневная прибыль: "
                              f"{self.manager.sales_data.groupby('Дата')['Прибыль'].sum().mean():,.0f} руб.")
        except Exception as e:
            messagebox.showerror("Ошибка", f"❌ Ошибка при генерации данных: {str(e)}")
            self.status_bar.config(text="❌ Ошибка при генерации данных")
    
    def analyze_data(self):
        """Запуск анализа данных"""
        self.status_bar.config(text="📈 Анализ данных...")
        self.root.update()
        
        try:
            results = self.manager.analyze()
            
            if results is None:
                messagebox.showwarning("Внимание", "Нет данных для анализа. Сначала сгенерируйте данные.")
                self.status_bar.config(text="❌ Нет данных для анализа")
                return
            
            # Обновляем метрики
            self.update_metrics(results)
            
            # Обновляем детальный анализ
            self.update_details(results)
            
            # Обновляем рекомендации
            self.update_recommendations(results)
            
            # Обновляем графики
            self.update_charts(results)
            
            # Обновляем быстрые рекомендации
            self.update_quick_recommendations(results)
            
            self.status_bar.config(text="✅ Анализ завершен")
            self.apply_rec_btn.config(state='normal')
            
            # Показываем основные результаты
            forecast = results['forecast']
            messagebox.showinfo("Результаты анализа", 
                              f"📊 Анализ завершен!\n\n"
                              f"💰 Текущая прибыль: {results['avg_daily_profit']:,.0f} руб./день\n"
                              f"📈 Прогноз прибыли: {forecast['forecast_profit']:,.0f} руб./день\n"
                              f"🚀 Рост: +{forecast['growth_%']:.1f}%\n"
                              f"💵 Доп. прибыль в месяц: {forecast['additional_monthly']:,.0f} руб.\n\n"
                              f"🎯 Найдено рекомендаций: {len(results['price_optimization'])}")
            
        except Exception as e:
            messagebox.showerror("Ошибка", f"❌ Ошибка при анализе: {str(e)}")
            self.status_bar.config(text="❌ Ошибка при анализе")
    
    def update_metrics(self, results):
        """Обновление метрик на вкладке результатов"""
        metric_values = {
            'total_profit': f"{results['total_profit']:,.0f}",
            'avg_daily': f"{results['avg_daily_profit']:,.0f}",
            'growth': f"+{results['forecast']['growth_%']:.1f}",
            'additional': f"{results['forecast']['additional_monthly']:,.0f}"
        }
        
        for key, label in self.metrics:
            if key in metric_values:
                label.config(text=metric_values[key])
    
    def update_details(self, results):
        """Обновление детального анализа"""
        # Очищаем TreeView
        for item in self.details_tree.get_children():
            self.details_tree.delete(item)
        
        # Заполняем данными
        for _, row in results['product_analysis'].iterrows():
            # Получаем категорию из меню менеджера
            category = self.manager.menu[row['Продукт']]['category'] if row['Продукт'] in self.manager.menu else 'N/A'
            
            self.details_tree.insert('', 'end', values=(
                row['Продукт'],
                f"{row['Кол-во продаж']:.0f}",
                f"{row['Общая прибыль']:,.0f} ₽",
                f"{row['Ср. прибыль']:.0f} ₽",
                f"{row['Маржа %']:.1f}%",
                category
            ))
    
    def update_recommendations(self, results):
        """Обновление рекомендаций"""
        # Очищаем TreeView
        for item in self.rec_tree.get_children():
            self.rec_tree.delete(item)
        
        # Заполняем данными
        optimization = results['price_optimization']
        
        for _, row in optimization.iterrows():
            if row['Изменение %'] != 0:
                action = "ПОВЫСИТЬ" if row['Изменение %'] > 0 else "ПОНИЗИТЬ"
                
                # Создаем элемент
                item_id = self.rec_tree.insert('', 'end', values=(
                    row['Продукт'],
                    f"{row['Текущая цена']:.0f} ₽",
                    f"{row['Оптимальная цена']:.0f} ₽",
                    f"{row['Изменение %']:+.1f}%",
                    f"{row['Рост прибыли %']:+.1f}%",
                    action
                ))
                
                # Раскрашиваем в зависимости от действия
                if row['Изменение %'] > 0:
                    self.rec_tree.item(item_id, tags=('increase',))
                else:
                    self.rec_tree.item(item_id, tags=('decrease',))
        
        # Настраиваем теги для цветов
        self.rec_tree.tag_configure('increase', background='#d4edda')
        self.rec_tree.tag_configure('decrease', background='#f8d7da')
    
    def update_quick_recommendations(self, results):
        """Обновление быстрых рекомендаций"""
        self.quick_rec_text.delete(1.0, tk.END)
        
        optimization = results['price_optimization']
        top_recommendations = optimization.nlargest(3, 'Рост прибыли %')
        
        if len(top_recommendations) > 0:
            text = "🚀 ТОП-3 рекомендации для быстрого роста прибыли:\n\n"
            
            for _, row in top_recommendations.iterrows():
                if row['Изменение %'] != 0:
                    action = "ПОВЫСИТЬ" if row['Изменение %'] > 0 else "ПОНИЗИТЬ"
                    text += f"• {row['Продукт']}: {action} цену на {abs(row['Изменение %']):.1f}%\n"
                    text += f"  С {row['Текущая цена']:.0f} ₽ до {row['Оптимальная цена']:.0f} ₽\n"
                    text += f"  Ожидаемый рост прибыли: +{row['Рост прибыли %']:.1f}%\n\n"
            
            text += "💡 Нажмите 'Применить рекомендации' для автоматического обновления цен."
        else:
            text = "📊 Все цены оптимальны. Рекомендаций по изменению нет."
        
        self.quick_rec_text.insert(1.0, text)
        self.quick_rec_text.config(state='disabled')
    
    def update_charts(self, results):
        """Обновление графики"""
        # Очищаем фрейм
        for widget in self.charts_frame.winfo_children():
            widget.destroy()
        
        try:
            # Создаем 2 графика
            fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(12, 8))
            plt.subplots_adjust(hspace=0.4, wspace=0.3)
            
            # 1. Динамика прибыли
            daily_profit = results['daily_profit']
            ax1.plot(daily_profit.index, daily_profit.values, 'b-', linewidth=2, alpha=0.7)
            ax1.axhline(y=results['avg_daily_profit'], color='r', linestyle='--', 
                       label=f'Средняя: {results["avg_daily_profit"]:,.0f} руб.')
            ax1.set_title('📈 Динамика прибыли по дням', fontsize=12, fontweight='bold')
            ax1.set_xlabel('Дата')
            ax1.set_ylabel('Прибыль, руб.')
            ax1.grid(True, alpha=0.3)
            ax1.legend()
            ax1.tick_params(axis='x', rotation=45)
            
            # 2. Топ продуктов
            top_products = results['product_analysis'].nlargest(8, 'Общая прибыль')
            bars = ax2.barh(top_products['Продукт'], top_products['Общая прибыль'], 
                          color=plt.cm.viridis(np.linspace(0.2, 0.8, len(top_products))))
            
            for bar in bars:
                width = bar.get_width()
                ax2.text(width, bar.get_y() + bar.get_height()/2, 
                        f'{width:,.0f}', ha='left', va='center')
            
            ax2.set_title('🏆 Самые прибыльные продукты', fontsize=12, fontweight='bold')
            ax2.set_xlabel('Прибыль, руб.')
            
            # 3. Рекомендации по ценам
            optimization = results['price_optimization']
            products = optimization['Продукт']
            changes = optimization['Изменение %']
            
            colors = ['green' if c > 0 else 'red' for c in changes]
            ax3.bar(products, changes, color=colors, alpha=0.7)
            ax3.set_title('💵 Рекомендуемые изменения цен', fontsize=12, fontweight='bold')
            ax3.set_xlabel('Продукт')
            ax3.set_ylabel('Изменение, %')
            ax3.tick_params(axis='x', rotation=45)
            ax3.grid(True, alpha=0.3, axis='y')
            
            # 4. Прогноз роста
            labels = ['Текущая\nприбыль', 'Прогноз\nприбыли']
            current = results['forecast']['current_profit']
            forecast = results['forecast']['forecast_profit']
            values = [current, forecast]
            
            ax4.bar(labels, values, color=['blue', 'green'], alpha=0.7)
            ax4.set_title('📊 Прогноз роста прибыли', fontsize=12, fontweight='bold')
            ax4.set_ylabel('Прибыль в день, руб.')
            ax4.grid(True, alpha=0.3, axis='y')
            
            # Добавляем значения на бары
            for i, v in enumerate(values):
                ax4.text(i, v, f'{v:,.0f}', ha='center', va='bottom', fontweight='bold')
            
            # Отображаем графики в Tkinter
            canvas = FigureCanvasTkAgg(fig, self.charts_frame)
            canvas.draw()
            canvas.get_tk_widget().pack(fill='both', expand=True)
            
        except Exception as e:
            ttk.Label(self.charts_frame, 
                     text=f"❌ Ошибка при создании графиков: {str(e)}",
                     font=('Arial', 10)).pack(expand=True)
    
    def edit_price(self):
        """Редактирование цены продукта"""
        selected = self.menu_tree.selection()
        if not selected:
            messagebox.showwarning("Внимание", "Выберите продукт для редактирования цены")
            return
        
        item = self.menu_tree.item(selected[0])
        product = item['values'][0]
        current_price = float(item['values'][1].replace(' ₽', ''))
        cost = self.manager.menu[product]['cost']
        
        # Диалоговое окно для изменения цены
        new_price = simpledialog.askfloat(
            "Изменение цены",
            f"Текущая цена {product}: {current_price:.0f} ₽\n"
            f"Себестоимость: {cost:.0f} ₽\n\n"
            "Введите новую цену:",
            initialvalue=current_price,
            minvalue=cost,
            maxvalue=cost * 5
        )
        
        if new_price and new_price != current_price:
            # Сохраняем изменение в базу данных
            change_percent = self.manager.save_price_change(
                product, current_price, new_price, "Ручное изменение", "пользователь"
            )
            
            # Обновляем отображение меню
            self.update_menu_display()
            
            # Показываем сообщение
            messagebox.showinfo("Успех", 
                              f"✅ Цена {product} изменена!\n\n"
                              f"📊 С {current_price:.0f} ₽ до {new_price:.0f} ₽\n"
                              f"📈 Изменение: {change_percent:+.1f}%")
    
    def apply_recommendations(self):
        """Применение всех рекомендаций"""
        if self.manager.results is None:
            messagebox.showwarning("Внимание", "Сначала запустите анализ данных")
            return
        
        optimization = self.manager.results['price_optimization']
        changes_made = 0
        
        for _, row in optimization.iterrows():
            if row['Изменение %'] != 0:
                product = row['Продукт']
                old_price = row['Текущая цена']
                new_price = row['Оптимальная цена']
                
                # Сохраняем изменение в базу данных
                action = "Авто: Повышение" if row['Изменение %'] > 0 else "Авто: Понижение"
                self.manager.save_price_change(product, old_price, new_price, action, "система")
                changes_made += 1
        
        # Обновляем отображение меню
        self.update_menu_display()
        
        # Показываем результат
        messagebox.showinfo("Успех", 
                          f"✅ Применено {changes_made} рекомендаций!\n\n"
                          f"💾 Все изменения сохранены в базе данных.\n"
                          f"🔄 Для обновления данных с новыми ценами перегенерируйте продажи.")
    
    def show_price_history(self):
        """Показать историю изменений цен"""
        selected = self.menu_tree.selection()
        product = None
        
        if selected:
            item = self.menu_tree.item(selected[0])
            product = item['values'][0]
        
        history = self.manager.get_price_history(product, limit=50)
        
        if not history:
            messagebox.showinfo("История", 
                              "История изменений цен отсутствует" + 
                              (f" для {product}" if product else ""))
            return
        
        # Создаем окно с историей
        history_window = tk.Toplevel(self.root)
        history_window.title(f"История изменений цен" + (f" - {product}" if product else ""))
        history_window.geometry("800x500")
        
        # TreeView для истории
        columns = ('Дата', 'Продукт', 'Старая цена', 'Новая цена', 'Изменение %', 'Действие', 'Пользователь')
        tree = ttk.Treeview(history_window, columns=columns, show='headings', height=20)
        
        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=100)
        
        # Заполняем данными
        for record in history:
            tree.insert('', 'end', values=(
                record[0],
                record[1],
                f"{record[2]:.0f} ₽",
                f"{record[3]:.0f} ₽",
                f"{record[4]:+.1f}%",
                record[5],
                record[6]
            ))
        
        # Полоса прокрутки
        scrollbar = ttk.Scrollbar(history_window, orient='vertical', command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        
        tree.pack(side='left', fill='both', expand=True, padx=10, pady=10)
        scrollbar.pack(side='right', fill='y')
    
    def show_database_stats(self):
        """Показать статистику базы данных"""
        stats = self.manager.get_statistics()
        
        stats_window = tk.Toplevel(self.root)
        stats_window.title("Статистика базы данных")
        stats_window.geometry("600x500")
        
        # Основная информация
        main_frame = ttk.LabelFrame(stats_window, text="📊 Основная статистика", padding=15)
        main_frame.pack(fill='x', padx=10, pady=10)
        
        stats_text = f"""
        📈 Общая статистика:
        • Всего продаж: {stats.get('total_sales', 0):,}
        • Общая прибыль: {stats.get('total_profit', 0):,.0f} ₽
        • Средняя прибыль за продажу: {stats.get('avg_profit', 0):.0f} ₽
        • Количество дней: {stats.get('days_count', 0)}
        
        📋 История анализов:
        """
        
        # История анализов
        analysis_history = self.manager.get_analysis_history(limit=5)
        if analysis_history:
            for i, record in enumerate(analysis_history, 1):
                date, total_profit, avg_daily, rec_count, growth, additional = record
                stats_text += f"\n{i}. {date[:10]}: {rec_count} рек., рост {growth}%"
        else:
            stats_text += "\nНет данных об анализах"
        
        # Топ продуктов
        if 'product_stats' in stats and stats['product_stats']:
            stats_text += "\n\n🏆 Топ продуктов по прибыли:"
            for i, (product, sales_count, profit, avg_profit) in enumerate(stats['product_stats'][:5], 1):
                stats_text += f"\n{i}. {product}: {profit:,.0f} ₽ ({sales_count} продаж)"
        
        # Отображаем статистику
        text_widget = tk.Text(main_frame, height=20, width=70)
        text_widget.insert(1.0, stats_text)
        text_widget.config(state='disabled')
        text_widget.pack(fill='both', expand=True)
    
    def update_db_stats(self):
        """Обновить статистику базы данных"""
        # Очищаем TreeView
        for item in self.db_tables_tree.get_children():
            self.db_tables_tree.delete(item)
        
        # Получаем количество записей в каждой таблице
        tables = ['menu', 'price_changes', 'sales_data', 'analysis_history', 'settings']
        descriptions = {
            'menu': 'Продукты меню с ценами и категориями',
            'price_changes': 'История изменений цен',
            'sales_data': 'Данные о продажах',
            'analysis_history': 'История анализов',
            'settings': 'Настройки системы'
        }
        
        for table in tables:
            try:
                self.manager.cursor.execute(f"SELECT COUNT(*) FROM {table}")
                count = self.manager.cursor.fetchone()[0]
                self.db_tables_tree.insert('', 'end', values=(table, f"{count:,}", descriptions[table]))
            except Exception as e:
                self.db_tables_tree.insert('', 'end', values=(table, 'ошибка', descriptions[table]))
        
        messagebox.showinfo("Обновлено", "Статистика базы данных обновлена!")
    
    def clear_sales_data(self):
        """Очистка данных о продажах"""
        confirm = messagebox.askyesno("Подтверждение", 
                                     "Вы уверены, что хотите очистить все данные о продажах?\n"
                                     "Это действие нельзя отменить.")
        
        if confirm:
            try:
                self.manager.clear_sales_data()
                messagebox.showinfo("Успех", "Данные о продажах успешно очищены!")
                self.analyze_btn.config(state='disabled')
            except Exception as e:
                messagebox.showerror("Ошибка", f"Ошибка при очистке данных: {str(e)}")
    
    def run(self):
        """Запуск приложения"""
        self.root.mainloop()

if __name__ == "__main__":
    app = AdvancedCafeApp()
    app.run()