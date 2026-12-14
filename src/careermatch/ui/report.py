from weakref import ref

import streamlit as st
from streamlit.proto.DownloadButton_pb2 import DownloadButton

from careermatch.ui.archive import archive, identifier
from careermatch.ui.diagnostics import build_report, checked_entries
from careermatch.ui.session import Workflow


def download(flow: Workflow, source, service, report_id, *, geo=False, descriptions=False):
    owner = ref(flow)
    epoch = flow.report_epoch

    def generate():
        current = owner()
        if current is None or current.report_epoch != epoch or current.busy or current.expired:
            raise ValueError("Report invalidated")
        manifest, details = build_report(
            current, source, service, geo=geo, descriptions=descriptions
        )
        data = archive(report_id, manifest, details)
        checked_entries(current, source, service)
        if current.report_epoch != epoch or current.expired:
            raise ValueError("Report invalidated")
        return data

    return generate


def report_panel(flow: Workflow, source, t, service=None):
    with st.expander(t("report")):
        st.caption(t("report_private"))
        if not hasattr(DownloadButton(), "deferred_file_id"):
            st.info(t("report_update"))
            return
        key = f"report_{flow.generation}_{flow.report_epoch}"
        name = identifier(
            st.text_input(t("report_id"), value="test", key=key + "_id", max_chars=48)
        )
        geo = st.checkbox(t("report_geo"), key=key + "_geo", disabled=not flow.preferences)
        descriptions = st.checkbox(
            t("report_jobs"),
            key=key + "_jobs",
            disabled=source == "live" or not (flow.result and flow.result.recommendations),
        )
        st.download_button(
            t("report_download"),
            data=download(flow, source, service, name, geo=geo, descriptions=descriptions),
            file_name=f"CareerMatch_{name}.zip",
            mime="application/zip",
            on_click="ignore",
            key=key + "_zip",
        )
