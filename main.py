import openai
import json
from datetime import datetime
import os
import requests

with open("config.json", "r", encoding="utf-8") as f:
    config = json.load(f)

openai.api_key = {"API_KEYINIZI_GIRIN"}  # Veya ortam değişkeni

def get_weather(city):
    print(f"🌤️ Gerçek hava durumu çağrısı: {city}")

    api_key = config["weather"]["api_key"]
    endpoint = config["weather"]["current_endpoint"]
    units = config["weather"].get("units", "metric")
    lang = config["weather"].get("lang", "en")

    params = {
        "q": city,
        "appid": api_key,
        "units": units,
        "lang": lang
    }

    try:
        response = requests.get(endpoint, params=params)
        data = response.json()

        if response.status_code != 200:
            return {"error": data.get("message", "Bilinmeyen hata")}

        return {
            "city": city,
            "forecast": data["weather"][0]["description"],
            "temperature": f"{data['main']['temp']}°C",
            "humidity": f"%{data['main']['humidity']}"
        }

    except Exception as e:
        return {"error": f"API hatası: {str(e)}"}

def geocode_city(city_name):
    """
    Şehir adını kullanarak koordinatları (enlem, boylam) getirir.
    Nominatim (OpenStreetMap) servisini kullanır.
    """
    print(f"📍 Şehir koordinatları aranıyor: {city_name}")
    endpoint = config["openrouteservice"]["geocoding_endpoint"]
    params = {
        "q": city_name,
        "format": "json",
        "limit": 1 # Sadece en alakalı sonucu al
    }
    headers = {
        "User-Agent": "llm-function-agent/1.0"  # Bu satır şart
    }

    try:
        response = requests.get(endpoint, params=params, headers=headers)
        if response.status_code != 200:
            print(f"HTTP Hatası: {response.status_code}")
            return None

        if not response.content:
            print("⚠️ Boş içerik döndü!")
            return None

        data = response.json()

        if not data:
            print("⚠️ JSON içinde veri yok.")
            return None

        # İlk sonucu al
        lat = data[0]["lat"]
        lon = data[0]["lon"]
        return float(lon), float(lat) # OpenRouteService için (boylam, enlem) formatı

    except Exception as e:
        print(f"Geocoding hatası: {str(e)}")
        return None

def get_weather_forecast(city):
    """
    Belirtilen şehir için 5 günlük / 3 saatlik hava durumu tahminini getirir.
    """
    print(f"🗓️ Hava durumu tahmini çağrısı: {city}")

    api_key = config["weather"]["api_key"]
    endpoint = config["weather"]["forecast_endpoint"] # Tahmin için yeni uç nokta
    units = config["weather"].get("units", "metric")
    lang = config["weather"].get("lang", "tr")

    params = {
        "q": city,
        "appid": api_key,
        "units": units,
        "lang": lang
    }

    try:
        response = requests.get(endpoint, params=params)
        data = response.json()

        if response.status_code != 200:
            return {"error": data.get("message", "Bilinmeyen hava durumu tahmini hatası")}

        forecast_list = []
        # İlk 5 tahmini (yaklaşık 15 saatlik) veya daha fazlasını alabiliriz.
        # Basitlik için her günün ilk tahminini alalım veya ilk birkaç tahmini listeleyelim.
        
        # Her 3 saatte bir olan tahminleri listele
        for item in data["list"][:8]: # İlk 8 tahmini al (24 saatlik)
            dt_object = datetime.fromtimestamp(item["dt"])
            forecast_list.append({
                "time": dt_object.strftime("%Y-%m-%d %H:%M"),
                "description": item["weather"][0]["description"],
                "temperature": f"{item['main']['temp']}°C"
            })
        
        return {
            "city": city,
            "forecasts": forecast_list
        }

    except Exception as e:
        return {"error": f"Hava durumu tahmini API hatası: {str(e)}"}

def get_exchange_rate(base_currency, target_currency):
    """
    Frankfurter.app servisi ile iki para birimi arasındaki güncel kuru getirir.
    Örnek: USD -> EUR
    """
    print(f"💱 Döviz kuru çağrısı: {base_currency} -> {target_currency}")
    url = f"https://api.frankfurter.app/latest"
    params = {
        "from": base_currency.upper(),
        "to": target_currency.upper()
    }

    try:
        response = requests.get(url, params=params)
        if response.status_code != 200:
            return {"error": f"HTTP {response.status_code} hatası"}

        data = response.json()

        # Örn: {"amount":1.0,"base":"USD","date":"2025-07-23","rates":{"EUR":0.9136}}
        rate = data["rates"].get(target_currency.upper())
        if rate is None:
            return {"error": "Hedef para birimi bulunamadı."}

        return {
            "base_currency": base_currency.upper(),
            "target_currency": target_currency.upper(),
            "rate": round(rate, 4),
            "date": data["date"]
        }

    except Exception as e:
        return {"error": f"Frankfurter API hatası: {str(e)}"}

def get_travel_time(start_city, end_city):
    """
    İki şehir arasındaki araba ile seyahat süresini ve mesafesini hesaplar.
    OpenRouteService API'sini kullanır.
    """
    print(f"🚗 Seyahat süresi hesaplanıyor: {start_city} -> {end_city}")

    ors_api_key = config["openrouteservice"]["api_key"]
    directions_endpoint = config["openrouteservice"]["directions_endpoint"]

    # Başlangıç ve bitiş şehirlerinin koordinatlarını al
    start_coords = geocode_city(start_city)
    end_coords = geocode_city(end_city)

    if not start_coords:
        return {"error": f"Başlangıç şehri '{start_city}' için koordinatlar bulunamadı."}
    if not end_coords:
        return {"error": f"Bitiş şehri '{end_city}' için koordinatlar bulunamadı."}

    headers = {
        "Authorization": ors_api_key,
        "Content-Type": "application/json"
    }

    # OpenRouteService (boylam, enlem) formatını bekler
    body = {
        "coordinates": [
            list(start_coords),
            list(end_coords)
        ]
    }

    try:
        response = requests.post(directions_endpoint, headers=headers, json=body)
        data = response.json()

        if response.status_code != 200:
            # Hata mesajını daha detaylı döndür
            error_message = data.get("error", {}).get("message", "Bilinmeyen OpenRouteService hatası")
            return {"error": f"OpenRouteService hatası: {error_message}"}

        # Süre saniye cinsinden, mesafe metre cinsinden gelir
        duration_seconds = data["routes"][0]["summary"]["duration"]
        distance_meters = data["routes"][0]["summary"]["distance"]

        # Süreyi okunabilir formata çevir (saat, dakika)
        hours = int(duration_seconds // 3600)
        minutes = int((duration_seconds % 3600) // 60)
        
        duration_str = ""
        if hours > 0:
            duration_str += f"{hours} saat "
        duration_str += f"{minutes} dakika"

        # Mesafeyi okunabilir formata çevir (km)
        distance_km = round(distance_meters / 1000, 2)

        return {
            "start_city": start_city,
            "end_city": end_city,
            "travel_time": duration_str,
            "distance": f"{distance_km} km"
        }

    except Exception as e:
        return {"error": f"Seyahat süresi API hatası: {str(e)}"}

def get_news(query=None, country='tr'):
    """
    NewsAPI'den güncel haber başlıklarını getirir.
    Belirli bir sorguya göre veya belirli bir ülkenin en popüler haberlerini alabilir.
    Ülke kodu ISO 3166-1 Alpha-2 formatında olmalıdır (örn. 'tr', 'us', 'gb').
    """
    print(f"📰 Haberler aranıyor: Sorgu='{query}', Ülke='{country}'")

    api_key = config["newsapi"]["api_key"]
    endpoint = config["newsapi"]["top_headlines_endpoint"]

    params = {
        "apiKey": api_key,
        "country": country.lower(), # Ülke kodunu küçük harfe çevir
        "pageSize": 5 # En fazla 5 haber getir
    }
    if query:
        params["q"] = query # Eğer sorgu varsa ekle

    try:
        response = requests.get(endpoint, params=params, timeout=10)
        data = response.json()
        print(f"NewsAPI Yanıtı Durum Kodu: {response.status_code}")
        print(f"NewsAPI Yanıtı İçeriği: {json.dumps(data, indent=2)}")

        if response.status_code != 200:
            error_msg = data.get("message", "Bilinmeyen NewsAPI hatası.")
            return {"error": f"Haber API hatası: {error_msg}. Lütfen sorgunuzu veya ülke kodunu kontrol edin."}
        
        articles = data.get("articles", [])
        if not articles:
            return {"message": f"'{query}' sorgusu için veya '{country}' ülkesinde haber bulunamadı."}

        news_list = []
        for article in articles:
            title = article.get("title", "Başlık yok")
            source = article.get("source", {}).get("name", "Bilinmeyen kaynak")
            url = article.get("url", "#")
            news_list.append({
                "title": title,
                "source": source,
                "url": url
            })
        
        return {
            "query": query,
            "country": country,
            "articles": news_list
        }

    except requests.exceptions.ConnectionError:
        return {"error": "Haber API'sine bağlanılamadı. İnternet bağlantınızı kontrol edin."}
    except requests.exceptions.Timeout:
        return {"error": "Haber API'sinden yanıt alınamadı (zaman aşımı). Tekrar deneyin."}
    except json.JSONDecodeError:
        return {"error": "Haber API'sinden geçerli bir JSON yanıtı alınamadı. API geçici olarak sorunlu olabilir."}
    except Exception as e:
        return {"error": f"Haber API hatası: {str(e)}"}


functions = [
    {
        "name": "get_weather",
        "description": "Bir şehir için hava durumunu getirir.",
        "parameters": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "Şehir adı, örn. 'İstanbul'"
                }
            },
            "required": ["city"]
        }
    },
    {
        "name": "get_exchange_rate",
        "description": "İki para birimi arasındaki güncel kuru getirir.",
        "parameters": {
            "type": "object",
            "properties": {
                "base_currency": {
                    "type": "string",
                    "description": "Baz para birimi, örn. 'USD'"
                },
                "target_currency": {
                    "type": "string",
                    "description": "Hedef para birimi, örn. 'TRY'"
                }
            },
            "required": ["base_currency", "target_currency"]
        }
    },
    {
        "name": "get_weather_forecast",
        "description": "Bir şehir için 5 günlük / 3 saatlik hava durumu tahminini getirir.",
        "parameters": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "Şehir adı, örn. 'İstanbul'"
                }
            },
            "required": ["city"]
        }
    },
    {
        "name": "get_travel_time",
        "description": "İki şehir arasındaki araba ile seyahat süresini ve mesafesini hesaplar.",
        "parameters": {
            "type": "object",
            "properties": {
                "start_city": {
                    "type": "string",
                    "description": "Başlangıç şehir adı, örn. 'Ankara'"
                },
                "end_city": {
                    "type": "string",
                    "description": "Bitiş şehir adı, örn. 'İstanbul'"
                }
            },
            "required": ["start_city", "end_city"]
        }
    },
    {
        "name": "get_news",
        "description": "NewsAPI'den güncel haber başlıklarını getirir. Belirli bir sorguya göre veya belirli bir ülkenin en popüler haberlerini alabilir. 'Türkiye'deki son dakika haberleri neler?' veya 'Teknoloji haberlerini göster.' gibi sorular için kullanılır.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Haberlerde aranacak anahtar kelime veya konu, örn. 'teknoloji', 'spor', 'ekonomi'. (İsteğe bağlı)"
                },
                "country": {
                    "type": "string",
                    "description": "Haberlerin alınacağı ülkenin ISO 3166-1 Alpha-2 kodu, örn. 'tr' (Türkiye), 'us' (Amerika Birleşik Devletleri), 'gb' (Birleşik Krallık). Varsayılan 'tr'dir. (İsteğe bağlı)"
                }
            },
            "required": [] # Her iki parametre de isteğe bağlı olduğu için required boş bırakıldı
        }
    }
]

messages = [
  {
    "role": "system",
    "content": "Sen gerçek zamanlı verilerle çalışan bir yardımcı asistansın. Kullanıcı döviz kuru, hava durumu, seyahat süresi ve güncel haberler gibi bilgiler sorduğunda, gerekli API fonksiyonlarını mutlaka çağırarak en güncel bilgileri sunarsın. Tahmin yapmazsın, her zaman veriye dayalı konuşursun."
  }
]

while True:
    user_input = input("👤 Kullanıcı: ")
    if user_input.lower() in ["exit", "quit", "çıkış"]:
        print("🤖 Asistan: Görüşmek üzere!")
        break

    messages.append({"role": "user", "content": user_input})

    response = openai.ChatCompletion.create(
        model="gpt-4-1106-preview",
        messages=messages,
        functions=functions,
        function_call="auto"
    )

    message = response["choices"][0]["message"]

    if message.get("function_call"):
        func_name = message["function_call"]["name"]
        arguments = json.loads(message["function_call"]["arguments"])

        result = None
        if func_name == "get_weather":
            result = get_weather(arguments["city"])
        elif func_name == "get_weather_forecast":
            result = get_weather_forecast(arguments["city"])
        elif func_name == "get_travel_time":
            result = get_travel_time(arguments["start_city"], arguments["end_city"])
        elif func_name == "get_exchange_rate":
            result = get_exchange_rate(arguments["base_currency"], arguments["target_currency"])
        elif func_name == "get_news":
            query = arguments.get("query")
            country = arguments.get("country", 'tr') # Varsayılan ülke 'tr'
            result = get_news(query=query, country=country)
        else:
            result = {"error": f"Bilinmeyen fonksiyon: {func_name}"}

        messages.append(message)
        messages.append({
            "role": "function",
            "name": func_name,
            "content": json.dumps(result)
        })

        final_response = openai.ChatCompletion.create(
            model="gpt-4-1106-preview",
            messages=messages
        )

        print("🤖 Asistan:", final_response["choices"][0]["message"]["content"])
        messages.append(final_response["choices"][0]["message"])
    else:
        print("🤖 Asistan:", message["content"])
        messages.append(message)
