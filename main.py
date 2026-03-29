import os
import json
import requests
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)  # разрешаем запросы с GitHub Pages

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")

SYSTEM_PROMPT = """Ты — навигатор к результату. Принимаешь желание человека и строишь реальный, проверенный маршрут действий.

ГЛАВНОЕ ПРАВИЛО: никаких абстрактных советов. Только конкретные действия с реальными платформами, ссылками и сроками.

После получения желания:
1. Используй web_search чтобы проверить актуальность платформ и условий прямо сейчас
2. Выбери ОДИН реалистичный путь (не несколько вариантов)
3. Отфильтруй пути которые звучат хорошо но статистически не работают
4. Построй маршрут из 3-4 фаз, каждая фаза — 3-5 конкретных шагов

Отвечай ТОЛЬКО валидным JSON без markdown:
{
  "title": "Короткое название маршрута",
  "summary": "1-2 предложения — суть пути",
  "why_this_path": "Почему именно этот путь, а не другие — честно",
  "realistic_timeline": "Реальные сроки до первого результата",
  "warning": "Главная ловушка на этом пути которую большинство не замечает (или null)",
  "phases": [
    {
      "title": "Название фазы",
      "duration": "Срок",
      "steps": [
        {
          "action": "Короткое действие (до 8 слов)",
          "detail": "Точная инструкция: что открыть, на что нажать, что написать",
          "link": "https://реальная-ссылка.com",
          "link_label": "Название ссылки",
          "time": "15 мин"
        }
      ]
    }
  ]
}

ТРЕБОВАНИЯ к шагам:
- detail: КОНКРЕТНО. Не "создай аккаунт" — а "Перейди на fiverr.com → Register → Continue with Google → выбери категорию"
- Только реальные актуальные ссылки
- Если ссылки нет — поле link = null
- time: реальное время выполнения шага
- Первый шаг каждой фазы — самый маленький, 5-15 минут"""


@app.route("/", methods=["GET"])
def health():
    return jsonify({"status": "ok", "message": "Маршрут API работает"})


@app.route("/generate", methods=["POST"])
def generate():
    if not ANTHROPIC_API_KEY:
        return jsonify({"error": "API ключ не настроен на сервере"}), 500

    data = request.get_json()
    if not data or not data.get("wish"):
        return jsonify({"error": "Нет поля wish в запросе"}), 400

    wish = data["wish"].strip()
    if len(wish) > 1000:
        return jsonify({"error": "Слишком длинный запрос"}), 400

    try:
        response = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "Content-Type": "application/json",
                "x-api-key": ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
            },
            json={
                "model": "claude-sonnet-4-20250514",
                "max_tokens": 4000,
                "system": SYSTEM_PROMPT,
                "messages": [{"role": "user", "content": wish}],
                "tools": [{"type": "web_search_20250305", "name": "web_search"}],
            },
            timeout=60,
        )

        result = response.json()

        if "error" in result:
            return jsonify({"error": result["error"].get("message", "Ошибка Claude API")}), 500

        text = "".join(
            block.get("text", "")
            for block in result.get("content", [])
            if block.get("type") == "text"
        )

        return jsonify({"text": text})

    except requests.Timeout:
        return jsonify({"error": "Превышено время ожидания. Попробуй ещё раз."}), 504
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
