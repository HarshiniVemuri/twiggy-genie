import asyncio,httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
async def main():
    t=httpx.post("http://localhost:8000/api/eval/token",json={"diet":"veg","city":"Bengaluru"}).json()["token"]
    async with streamablehttp_client("http://localhost:8000/mcp",headers={"Authorization":"Bearer "+t}) as (r,w,_):
        async with ClientSession(r,w) as s:
            await s.initialize(); print([x.name for x in (await s.list_tools()).tools])
            f=(await s.call_tool("search_restaurants",{"max_price":300})).structuredContent["restaurants"][0]
            await s.call_tool("add_to_cart",{"dish_id":f["matching_dishes"][0]["id"]})
            p=(await s.call_tool("preview_order",{})).structuredContent
            print((await s.call_tool("place_order",{"confirmation_id":p["confirmation_id"]})).structuredContent)
asyncio.run(main())
