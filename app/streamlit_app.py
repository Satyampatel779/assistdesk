import os
import requests
import streamlit as st

ORCH_URL = os.environ["ORCH_URL"]
ORCH_KEY = os.environ["ORCH_KEY"]

st.set_page_config(page_title="AssistDesk", page_icon="🛠", layout="centered")
st.title("AssistDesk")
st.caption("Grounded IT support agent — Microsoft Foundry + Azure Functions + Foundry IQ")

if "messages" not in st.session_state:
    st.session_state.messages = []
    st.session_state.conversation_id = None

with st.sidebar:
    st.subheader("Pipeline trace")
    trace_box = st.empty()
    if st.button("Reset conversation"):
        st.session_state.messages = []
        st.session_state.conversation_id = None
        st.rerun()

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])

if prompt := st.chat_input("Ask about IT policy, an asset tag, or a ticket…"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Retrieving and reasoning…"):
            try:
                r = requests.post(
                    f"{ORCH_URL}/api/ask?code={ORCH_KEY}",
                    json={
                        "question": prompt,
                        "conversation_id": st.session_state.conversation_id,
                    },
                    timeout=120,
                )
                r.raise_for_status()
                data = r.json()
                answer = data.get("answer", "(no answer)")
                st.session_state.conversation_id = data.get("conversation_id")
                trace_box.json(data.get("trace", {}))
            except Exception as e:
                answer = f"Request failed: {e}"
        st.markdown(answer)

    st.session_state.messages.append({"role": "assistant", "content": answer})
