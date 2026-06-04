# SearXNG Setup for JSON API Access

Run SearXNG locally with JSON format enabled for programmatic access (e.g., AI/LLM pipelines, news aggregation).

## Quick Start

```bash
# 1. Create config directory
mkdir -p ~/searxng

# 2. Write minimal settings.yml with JSON support
cat > ~/searxng/settings.yml << 'EOF'
use_default_settings: true
search:
  formats: [html, json, csv, rss]
server:
  secret_key: "replace-with-random-string"
  limiter: false
  method: POST
EOF

# 3. Start container
docker run -d \
  --name searxng \
  -p 4000:8080 \
  -v ~/searxng/settings.yml:/etc/searxng/settings.yml:ro \
  searxng/searxng
```

## Verify

```bash
# Should return JSON with results array
curl -s 'http://localhost:4000/search?q=test&format=json&categories=news' | python3 -m json.tool | head -20
```

## Configuration Details

### `settings.yml`

| Setting | Value | Why |
|---|---|---|
| `use_default_settings: true` | Loads all built-in search engines | Don't need to duplicate the 200+ engine configs |
| `search.formats` | `[html, json, csv, rss]` | Default only allows `html` — JSON returns 403 without this |
| `server.limiter` | `false` | Disables rate limiting for local/dev use |
| `server.method` | `POST` | Accepts search queries via POST (GET also works for HTML) |
| `server.secret_key` | random string | Required; change from default in production |

### Volume Mount

The config file is mounted read-only (`:ro`) into the container. Any changes require a restart:

```bash
docker restart searxng
```

## Using the JSON API

**Parameters:**

| Param | Value | Description |
|---|---|---|
| `q` | search query | Required |
| `format` | `json` | Returns JSON instead of HTML |
| `categories` | `news`, `general`, `images`, `videos` | Restrict to category |
| `language` | `en-US`, `de`, etc. | Language filter |
| `pageno` | `1`, `2`, ... | Pagination |
| `safesearch` | `0`, `1`, `2` | Safe search level |

**Example:**
```bash
curl -s -X POST 'http://localhost:4000/search' \
  -H 'X-Forwarded-For: 127.0.0.1' \
  -d 'q=interest+rates+2026&format=json&categories=news&language=en-US'
```

**Python client:**
```python
import requests

def search_news(query, limit=10, instance="http://localhost:4000"):
    resp = requests.get(f"{instance}/search", params={
        "q": query,
        "format": "json",
        "categories": "news",
        "language": "en-US",
    }, headers={
        "User-Agent": "MyApp/1.0",
        "X-Forwarded-For": "127.0.0.1",
    }, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    return [
        {
            "title": item.get("title", ""),
            "snippet": item.get("content", ""),
            "url": item.get("url", ""),
            "engine": item.get("engine", ""),
        }
        for item in data.get("results", [])[:limit]
    ]
```

## Troubleshooting

| Problem | Fix |
|---|---|
| `403 Forbidden` on JSON | Ensure `formats: [html, json]` in `settings.yml` |
| `X-Forwarded-For` error in logs | Add header to requests |
| Container exits immediately | Check `docker logs searxng` — likely a YAML syntax error |
| Port 4000 in use | Change mapping: `-p 4001:8080` and update `SEARXNG_URL` |
| No search results | Some engines may be blocked in your region; add more engines in settings |

## Clean Up

```bash
docker stop searxng
docker rm searxng
docker rmi searxng/searxng
```
