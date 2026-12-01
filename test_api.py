import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    api_key=os.getenv("ILMU_API_KEY"),
    base_url=os.getenv("ILMU_BASE_URL"),
)

response = client.chat.completions.create(
    model=os.getenv("ILMU_MODEL"),
    messages=[
        {"role": "system", "content": "You are a a grocery assistant. Extract items from receipt text and text int clean JSON list with keys: item,qty,unit,total_price."},
        {"role": "user", "content": "2 cartons Milo 1kg RM45.00, 5 bottles Kicap Kipas Udang RM32.50"}
    ]
)

print("API Test Successful. Response:")
print(response.choices[0].message.content)