from handler import handler
print(handler({"rawPath": "/health"}, None))
print(handler({"rawPath": "/search", "queryStringParameters": {"q": "nike", "page": "1"}}, None))
print(handler({"rawPath": "/search", "queryStringParameters": {"q": "nike", "page": "2"}}, None))