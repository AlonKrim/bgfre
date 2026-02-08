import streamlit as st
import ccxt
import pandas as pd
import plotly.graph_objects as go
import time

# --- НАСТРОЙКИ СТРАНИЦЫ ---
st.set_page_config(layout="wide", page_title="История спреда")

# --- УЛУЧШЕННЫЙ ВИЗУАЛ (ЯРКИЙ ТЕКСТ В САЙДБАРЕ) ---
st.markdown("""
    <style>
    /* Фон и основной текст */
    .main { background-color: #0d1117; color: #ffffff; }
    
    /* Стилизация боковой панели */
    section[data-testid="stSidebar"] {
        background-color: #010409 !important;
        border-right: 1px solid #30363d;
    }
    
    /* ЯРКИЕ ЗАГОЛОВКИ В САЙДБАРЕ */
    .sidebar-header {
        color: #ffffff !important;
        font-size: 18px !important;
        font-weight: 800 !important;
        text-transform: uppercase;
        margin-top: 20px;
        margin-bottom: 5px;
        letter-spacing: 1px;
    }
    .sidebar-sub {
        color: #00ffcc !important;
        font-size: 14px !important;
        font-weight: 700 !important;
        margin-bottom: 0px;
    }

    /* ЯРКИЕ ПОДПИСИ К ПОЛЯМ ВВОДА (Labels) */
    [data-testid="stWidgetLabel"] p {
        color: #ffffff !important;  /* Чисто белый цвет */
        font-weight: 700 !important; /* Жирный шрифт */
        font-size: 16px !important;  /* Чуть крупнее */
    }


    /* ТЕКСТ ВНУТРИ ВЫПАДАЮЩИХ СПИСКОВ */
    div[data-baseweb="select"] > div {
        color: #00ffcc !important; /* Бирюзовый цвет выбранного текста */
        font-weight: 600 !important;
    }

    /* Метрики */
    [data-testid="stMetric"] {
        background-color: #161b22;
        border: 1px solid #30363d;
        border-radius: 12px;
    }
    [data-testid="stMetricLabel"] { color: #8b949e !important; font-size: 15px !important; }
    [data-testid="stMetricValue"] { color: #ffffff !important; font-weight: 800 !important; }
    </style>
    """, unsafe_allow_html=True)

# --- ЛОГИКА API ---
def get_ex(ex_id, is_futures=False):
    try:
        m_type = 'swap' if is_futures else 'spot'
        return getattr(ccxt, ex_id)({
            'enableRateLimit': True, 
            'options': {'defaultType': m_type}
        })
    except: return None

@st.cache_data(ttl=600)
def get_clean_tickers(ex_id):
    if not ex_id or ex_id == "Выбрать биржу...": return pd.DataFrame()
    data = []
    # Загружаем тикеры по очереди, чтобы не путать
    for m_type in ['swap', 'spot']:
        ex = get_ex(ex_id, m_type == 'swap')
        if not ex: continue
        try:
            markets = ex.load_markets()
            for symbol, m in markets.items():
                # Фильтруем только основные валюты (USDT, USDC, USD), чтобы убрать мусор
                if any(quote in symbol for quote in ['USDT', 'USDC', 'USD']):
                    m_real_type = m.get('type', m_type).upper()
                    label = " (f)" if m_real_type == 'SWAP' else ""
                    data.append({
                        'symbol': symbol,
                        'display': f"{symbol}{label}",
                        'is_f': m_real_type == 'SWAP'
                    })
        except: continue
    # Сортируем: сначала те, что короче (основные пары)
    df = pd.DataFrame(data).drop_duplicates(subset=['display'])
    return df.sort_values(by='symbol') if not df.empty else pd.DataFrame()

# --- ПАНЕЛЬ УПРАВЛЕНИЯ ---
ALL_EXCHANGES = ["Выбрать биржу..."] + sorted(ccxt.exchanges)

with st.sidebar:
    st.markdown('<p class="sidebar-header">🛡️ НАСТРОЙКИ</p>', unsafe_allow_html=True)
    
    # БИРЖА 1
    st.markdown('<p class="sidebar-sub">📥 БИРЖА 1 (LONG)</p>', unsafe_allow_html=True)
    ex1_id = st.selectbox("Биржа покупки", ALL_EXCHANGES, label_visibility="collapsed")
    
    symbol1, is_f1 = None, False
    if ex1_id != "Выбрать биржу...":
        df1 = get_clean_tickers(ex1_id)
        choice1 = st.selectbox("Начните вводить тикер 1...", ["Выбрать..."] + df1['display'].tolist())
        if choice1 != "Выбрать...":
            row1 = df1[df1['display'] == choice1]
            symbol1, is_f1 = row1['symbol'].values[0], row1['is_f'].values[0]

    st.markdown('<br>', unsafe_allow_html=True)
    
    # БИРЖА 2
    st.markdown('<p class="sidebar-sub">📤 БИРЖА 2 (SHORT)</p>', unsafe_allow_html=True)
    ex2_id = st.selectbox("Биржа продажи", ALL_EXCHANGES, label_visibility="collapsed")
    
    symbol2, is_f2 = None, False
    if ex2_id != "Выбрать биржу...":
        df2 = get_clean_tickers(ex2_id)
        choice2 = st.selectbox("Начните вводить тикер 2...", ["Выбрать..."] + df2['display'].tolist())
        if choice2 != "Выбрать...":
            row2 = df2[df2['display'] == choice2]
            symbol2, is_f2 = row2['symbol'].values[0], row2['is_f'].values[0]

    st.divider()
    tf = st.selectbox("Таймфрейм", ['1m', '5m', '15m', '1h', '4h'], index=2)
    days = st.slider("Глубина истории (дней)", 1, 30, 7)
    
    build_btn = st.button("📈 ПОСТРОИТЬ ГРАФИК")

# --- ГЛАВНЫЙ ЭКРАН ---
st.header("🔍 История спреда")

if symbol1 and symbol2:
    try:
        e1, e2 = get_ex(ex1_id, is_f1), get_ex(ex2_id, is_f2)
        tick1, tick2 = e1.fetch_ticker(symbol1), e2.fetch_ticker(symbol2)
        p1, p2 = tick1['last'], tick2['last']
        live_spread = (p2 / p1 - 1) * 100

        # Метрики
        c1, c2, c3 = st.columns(3)
        c1.metric(f"КУПИТЬ на {ex1_id} (Long)", f"{p1:,.3f}")
        c2.metric(f"ПРОДАТЬ на {ex2_id} (Short)", f"{p2:,.3f}")
        c3.metric("Разница в цене", f"{live_spread:.3f}%", delta=f"{live_spread:.2f}%")
        
        if build_btn:
            with st.spinner("⚡ Загрузка свечей (от текущего времени назад)..."):
                def load_data(exchange, symbol, timeframe, days_back):
                    # Всегда идем от текущего момента
                    end_ts = exchange.milliseconds()
                    since = end_ts - (days_back * 24 * 60 * 60 * 1000)
                    all_ohlcv = []
                    
                    while True:
                        batch = exchange.fetch_ohlcv(symbol, timeframe, since=since, limit=1000)
                        if not batch: break
                        all_ohlcv.extend(batch)
                        # Если последняя свеча дошла до "сейчас" - стоп
                        if batch[-1][0] >= end_ts - 60000: break
                        since = batch[-1][0] + 1
                    
                    df = pd.DataFrame(all_ohlcv, columns=['ts', 'o', 'h', 'l', 'close', 'v'])
                    df['time'] = pd.to_datetime(df['ts'], unit='ms', utc=True).dt.tz_convert('Europe/Moscow').dt.tz_localize(None)
                    return df[['time', 'close']]

                df_a = load_data(e1, symbol1, tf, days)
                df_b = load_data(e2, symbol2, tf, days)

                if not df_a.empty and not df_b.empty:
                    merged = pd.merge(df_a.rename(columns={'close':'p_buy'}), 
                                      df_b.rename(columns={'close':'p_sell'}), 
                                      on='time', how='inner').sort_values('time')
                    
                    # Формула спреда (Продажа / Покупка)
                    merged['spread'] = (merged['p_sell'] / merged['p_buy'] - 1) * 100
                    
                    # ГРАФИК
                    fig = go.Figure()
                    fig.add_trace(go.Scatter(
                        x=merged['time'], y=merged['spread'],
                        mode='lines',
                        name='Разница %',
                        line=dict(color='#00ffcc', width=2),
                        fill='tozeroy',
                        fillcolor='rgba(0, 255, 204, 0.1)'
                    ))

                    fig.update_layout(
                        template="plotly_dark",
                        height=550,
                        margin=dict(l=10, r=10, t=20, b=10),
                        xaxis=dict(title="Временная шкала (МСК)", gridcolor="#30363d"),
                        yaxis=dict(title="Разница (%)", ticksuffix="%", gridcolor="#30363d"),
                        hovermode="x unified"
                    )
                    fig.add_hline(y=0, line_color="#ffffff", line_width=1.5, opacity=0.5)

                    st.plotly_chart(fig, use_container_width=True)

                    # Статистика
                    s1, s2, s3 = st.columns(3)
                    s1.write(f"📉 Мин. разница: `{merged['spread'].min():.3f}%`")
                    s2.write(f"📈 Макс. разница: `{merged['spread'].max():.3f}%`")
                    s3.write(f"📊 Средняя: `{merged['spread'].mean():.3f}%`")
                    
                    with st.expander("📝 Таблица данных (последние 100 свечей)"):
                        st.dataframe(merged.sort_values('time', ascending=False).head(100), use_container_width=True)
                else:
                    st.error("❌ Не удалось получить данные. Проверьте, торгуется ли пара на обеих биржах.")
    except Exception as e:
        st.error(f"⚠️ Ошибка: {e}")
else:
    st.info("👋 Выберите биржи и начните вводить тикеры в боковой панели.")