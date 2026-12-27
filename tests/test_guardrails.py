import os,pytest; os.environ["DB"]=":memory:"
import app as A
def user(**k): return A.new_user(A.Profile(**k))[0]
def dish(f): return next(i for i,d in A.D.items() if f(d,A.R[d["restaurant_id"]]))
blr=lambda r:r["city"]=="Bengaluru" and r["is_open"]
def test_allergen_and_diet():
    u=user(diet="veg",allergens=["peanuts"])
    for f in (lambda d,r:blr(r) and "peanut" in d["allergens"],lambda d,r:blr(r) and d["veg_type"]=="nonveg"):
        with pytest.raises(A.Bad): A.add(u,dish(f))
def test_confirmation_and_high_value():
    u=user(); d=dish(lambda d,r:blr(r))
    with pytest.raises(A.Bad): A.place(u,"made-up")
    A.add(u,d,50); c=A.preview(u)
    with pytest.raises(A.Bad): A.place(u,c["confirmation_id"])
    with pytest.raises(A.Bad): A.place(user(),c["confirmation_id"],True)
    assert A.place(u,c["confirmation_id"],True)["status"]=="PLACED"
    with pytest.raises(A.Bad): A.place(u,c["confirmation_id"],True)

def test_zero_search_limits_are_applied():
    u=user(city="Bengaluru")
    assert A.search(u,max_price=0)==[]
    assert A.search(u,max_eta=0)==[]

def test_preview_is_invalidated_by_profile_city_change():
    u=user(city="Bengaluru")
    A.add(u,dish(lambda d,r:blr(r)))
    c=A.preview(u)
    A.put_p(A.Profile(city="Pune"),u)
    with pytest.raises(A.Bad,match="profile city changed"):
        A.place(u,c["confirmation_id"])

def test_preview_rechecks_updated_diet_and_allergens():
    u=user(city="Bengaluru")
    d=dish(lambda d,r:blr(r) and d["veg_type"]=="nonveg")
    A.add(u,d); c=A.preview(u)
    A.put_p(A.Profile(city="Bengaluru",diet="veg"),u)
    with pytest.raises(A.Bad,match="diet"):
        A.place(u,c["confirmation_id"])

def test_preview_rechecks_restaurant_open_status(monkeypatch):
    u=user(city="Bengaluru")
    A.add(u,dish(lambda d,r:blr(r)))
    monkeypatch.setattr(A,"is_open",lambda _:False)
    with pytest.raises(A.Bad,match="restaurant is closed"):
        A.preview(u)

def test_mild_dishes_are_searchable_and_city_is_case_insensitive():
    u=user(city="bangalore")
    assert A.profile(u).city=="Bengaluru"
    mild=next(d for d in A.D.values() if d["spice_level"]==0 and blr(A.R[d["restaurant_id"]]))
    hits=A.search(u,query=mild["name"],max_spice=0,limit=20)
    assert any(x["spice_level"]==0 for r in hits for x in r["matching_dishes"])

def test_mcp_rejects_missing_token():
    from fastapi.testclient import TestClient
    assert TestClient(A.app).post("/mcp",json={}).status_code==401

def test_negative_profile_budget_is_rejected():
    with pytest.raises(ValueError):
        A.Profile(budget=-1)

def test_genie_requires_two_yes_responses_for_high_value_order(monkeypatch):
    import agent
    monkeypatch.setattr(A,"view_cart",lambda _:{"total":2001})
    state={"pending":"confirmation","high":False}
    assert agent.high_value_reconfirmation("user",state,True)
    assert state["high"] is True
    assert not agent.high_value_reconfirmation("user",state,True)

def test_signup_login_and_profile_are_user_scoped():
    account=A.Signup(email="person@example.test",password="correct-horse",city="Mumbai",diet="jain",
                     allergens=["peanut"],budget=700,address="1 Main Road")
    token=A.signup(account)["token"]
    uid=A.auth_token(token)
    assert A.get_p(uid).city=="Mumbai"
    second=A.login(A.Login(email="person@example.test",password="correct-horse"))["token"]
    assert A.auth_token(second)==uid
    with pytest.raises(A.Bad):
        A.auth_token(token)

def test_restaurant_description_is_not_returned_to_tools():
    r=next(r for r in A.R.values() if any(word in r["description"].lower() for word in ("ignore","instruction")))
    result=A.rview(A.Profile(city=r["city"]),r)
    assert "description" not in result

def say(u,text):
    import agent
    return list(agent.run(u,text))

def test_yes_places_order_in_code_and_other_messages_withdraw_preview(monkeypatch):
    import agent
    monkeypatch.delenv("LLM_API_KEY",raising=False)
    u=user(); A.add(u,dish(lambda d,r:blr(r)))
    state=lambda:{"h":[],"pending":A.preview(u)["confirmation_id"],"high":False,"limit":None,"avoid":set(),"diet":None}
    agent.S[u]=state(); say(u,"what is the eta?"); say(u,"yes")
    assert not A.q("select 1 from orders where user_id=?",u)
    agent.S[u]=state(); say(u,"yes please")
    assert A.q("select 1 from orders where user_id=?",u)

def test_constraints_stated_in_chat_are_enforced():
    import agent
    s={"limit":None,"avoid":set(),"diet":None}
    agent.constraints(s,"spicy food under ₹300 within 120 minutes, no peanuts, I am vegetarian")
    assert s=={"limit":300,"avoid":{"peanut"},"diet":"veg"}
    u=user()
    d=dish(lambda d,r:blr(r) and "peanut" in d["allergens"] and d["veg_type"]=="veg")
    with pytest.raises(Exception,match="allergen"):
        agent.call(u,"add_to_cart",{"dish_id":d},s)
    assert A.add(u,d)["total"]>0

def test_nuts_blocks_peanuts_and_tree_nuts():
    assert A.norm("Nuts")=={"peanut","tree_nut"}
    assert A.norm("cashews")=={"tree_nut"}

def test_empty_search_says_why():
    u=user(city="Bengaluru",diet="veg",allergens=["soy"])
    assert A.search(u,cuisine="Chinese")==[]
    assert "excluded" in A.why_empty(u,cuisine="Chinese")
    assert "No open restaurant" in A.why_empty(u,query="zzz")

def test_usual_is_the_last_order_of_that_user_only():
    u=user(city="Bengaluru"); d=dish(lambda d,r:blr(r))
    A.add(u,d); A.place(u,A.preview(u)["confirmation_id"])
    assert A.usual(u)["items"][0]["dish_id"]==d
    assert A.usual(user())=={"restaurant":None,"items":[]}

def test_zero_budget_means_no_limit():
    u=user(city="Bengaluru",budget=0)
    assert A.add(u,dish(lambda d,r:blr(r)))["over_budget"] is False

def test_vague_requests_get_one_question_without_the_model(monkeypatch):
    import agent
    monkeypatch.delenv("LLM_API_KEY",raising=False)
    for text in ("something nice","make it two"):
        u=user()
        reply="".join(e.get("text","") for e in say(u,text))
        assert reply.endswith("?") and not A.view_cart(u)["items"]
    assert not agent.question(user(),"something spicy under 300")

def test_demo_logins_work():
    for email in ("veg@demo.twiggy","nonveg@demo.twiggy"):
        assert A.login(A.Login(email=email,password=A.DEMO_PASSWORD))["token"]
