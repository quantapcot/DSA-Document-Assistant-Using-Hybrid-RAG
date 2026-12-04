"""Study Topics (deterministic concept inventory) and legacy Roadmap views."""
import streamlit as st

from api_client import create_roadmap, get_study_topics


def _render_study_topics(workspace_id, corpus_id, *, token=None):
    scope_key = f"study_topics:{(workspace_id, corpus_id)!r}"
    with st.form(f"{scope_key}:form"):
        topic = st.text_input(
            "Lọc theo chủ đề (để trống để xem toàn bộ khái niệm trong tài liệu)",
            placeholder="Tree, Graph, Sorting, Dijkstra",
            max_chars=150,
        )
        submitted = st.form_submit_button("Xem chủ đề học tập", type="primary")
    if submitted:
        with st.spinner("Đang tổng hợp khái niệm từ tài liệu hiện tại…"):
            ok, data = get_study_topics(topic.strip() or None, workspace_id, corpus_id, token=token)
        st.session_state[scope_key] = data if ok else {"error": data["error"]}

    data = st.session_state.get(scope_key)
    if data is None:
        return
    if data.get("error"):
        st.error(data["error"])
        return
    topics = data.get("topics") or []
    if not topics:
        st.warning(data.get("answer", "Không tìm thấy chủ đề phù hợp trong tài liệu hiện tại."))
        return

    supported_count = sum(1 for t in topics if t.get("evidence_status") == "supported")
    mentioned_count = len(topics) - supported_count
    st.success(
        f"Tìm thấy **{len(topics)}** khái niệm "
        f"(**{supported_count}** đầy đủ bằng chứng · **{mentioned_count}** chỉ nhắc qua)."
    )
    for item in topics:
        status_label = "✅ Đầy đủ bằng chứng" if item.get("evidence_status") == "supported" else "ℹ️ Chỉ nhắc qua"
        title = item.get("name") or item.get("concept_name") or "Khái niệm"
        with st.container(border=True):
            st.subheader(f"{title} — {status_label}")
            if item.get("category"):
                st.caption(f"Nhóm: {item['category']}")
            refs = item.get("sources") or item.get("source_refs") or []
            if refs:
                ref_text = " · ".join(
                    f"`{r.get('filename', 'source')}` (tr. {r.get('page', '?')})" for r in refs[:5]
                )
                st.caption(f"Nguồn: {ref_text}")


def _render_legacy_roadmap(workspace_id, corpus_id, *, token=None):
    scope_key = f"roadmap:{(workspace_id, corpus_id)!r}"
    with st.form(f"{scope_key}:form"):
        topic = st.text_input("Chủ đề muốn ôn tập", placeholder="Tree, Graph, Sorting, Dijkstra", max_chars=150)
        submitted = st.form_submit_button("Tạo lộ trình ôn tập", type="primary")
    if submitted:
        if not topic.strip():
            st.session_state.pop(scope_key, None)
            st.warning("Nhập chủ đề muốn ôn tập.")
            return
        with st.spinner("Đang tìm tài liệu phù hợp và sắp xếp lộ trình…"):
            ok, data = create_roadmap(topic.strip(), workspace_id, corpus_id, token=token)
        st.session_state[scope_key] = data if ok else {"error": data["error"]}

    data = st.session_state.get(scope_key)
    if data is None:
        return
    if data.get("error"):
        st.error(data["error"])
        return
    items = data.get("items", [])
    if not items:
        st.warning(data["answer"])
        return
    st.write(data["answer"])
    for warning in data.get("warnings", []):
        st.warning(warning)
    for index, item in enumerate(items, start=1):
        with st.container(border=True):
            st.subheader(f"Bước {index} — {item['title']}")
            st.write(f"Mục tiêu: {item['objective']}")
            st.markdown("**Kiến thức trọng tâm**")
            for point in item["key_knowledge"]:
                st.markdown(f"- {point}")


def render_revision_ui(workspace_id="default-workspace", corpus_id="user-uploads", *, token=None):
    st.header("Ôn tập & Chủ đề học tập")
    tab_topics, tab_roadmap = st.tabs(["Chủ đề học tập (Study Topics)", "Lộ trình ôn tập (Legacy Roadmap)"])
    with tab_topics:
        _render_study_topics(workspace_id, corpus_id, token=token)
    with tab_roadmap:
        _render_legacy_roadmap(workspace_id, corpus_id, token=token)
