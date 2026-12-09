"""Compatibility contracts for the split internal upload runner."""

from app.modules.regression.runners import internal_upload_runner
from app.modules.regression.runners.internal_upload import upload_client
from app.modules.regression.runners.internal_upload import response_collector
from app.modules.regression.runners.internal_upload import file_parser
from app.modules.regression.runners.internal_upload import websocket_session
from app.modules.regression.runners.internal_upload import runner


def test_legacy_runner_reexports_upload_client_functions():
    assert internal_upload_runner.get_chatflow_upload_category is upload_client.get_chatflow_upload_category
    assert internal_upload_runner.extract_upload_file_id is upload_client.extract_upload_file_id
    assert internal_upload_runner.upload_chatflow_file is upload_client.upload_chatflow_file


def test_upload_client_preserves_category_and_file_id_rules():
    assert upload_client.get_chatflow_upload_category("audio") == ("音频文件", "12")
    assert upload_client.get_chatflow_upload_category("image") == ("发票/收据", "10")
    assert upload_client.extract_upload_file_id({"data": {"id": "42"}}) == 42
    assert upload_client.extract_upload_file_id({"data": {"id": "invalid"}}) is None
    assert upload_client.extract_upload_file_id({"data": []}) is None


def test_legacy_runner_reexports_response_collector_functions():
    assert internal_upload_runner.extract_dialog_context is response_collector.extract_dialog_context
    assert internal_upload_runner.extract_node_id is response_collector.extract_node_id
    assert (
        internal_upload_runner.extract_flow_uuid_from_init_messages
        is response_collector.extract_flow_uuid_from_init_messages
    )
    assert (
        internal_upload_runner.extract_init_context_from_messages
        is response_collector.extract_init_context_from_messages
    )
    assert (
        internal_upload_runner.validate_upload_pass_response
        is response_collector.validate_upload_pass_response
    )


def test_legacy_runner_reexports_file_parser_functions():
    assert (
        internal_upload_runner.query_chatflow_file_content_once
        is file_parser.query_chatflow_file_content_once
    )
    assert internal_upload_runner.wait_chatflow_file_ready is file_parser.wait_chatflow_file_ready


def test_legacy_runner_reexports_websocket_session_functions():
    assert (
        internal_upload_runner._collect_ws_stream_messages
        is websocket_session.collect_stream_messages
    )
    assert (
        internal_upload_runner._find_first_error_message
        is websocket_session.find_first_error_message
    )


def test_legacy_runner_reexports_main_execution_entrypoint():
    assert (
        internal_upload_runner.execute_internal_api_upload_verification
        is runner.execute_internal_api_upload_verification
    )
    assert internal_upload_runner.build_internal_dialog_ws_url is runner.build_internal_dialog_ws_url
    assert internal_upload_runner.build_init_payload is runner.build_init_payload
    assert internal_upload_runner.build_upload_payload is runner.build_upload_payload
