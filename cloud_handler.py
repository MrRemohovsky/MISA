import httpx

from main import app


async def handler(event, context):
    params = event.get("queryStringParameters") or {}

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://misa",
    ) as client:
        response = await client.request(
            event.get("httpMethod") or "GET",
            "/api/earthquakes",
            params=params,
        )

    return {
        "statusCode": response.status_code,
        "headers": {"Content-Type": response.headers["content-type"]},
        "body": response.text,
        "isBase64Encoded": False,
    }
