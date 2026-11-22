from google.protobuf import struct_pb2 as _struct_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class ListAuthorizedToolsRequest(_message.Message):
    __slots__ = ("conversation_id",)
    CONVERSATION_ID_FIELD_NUMBER: _ClassVar[int]
    conversation_id: str
    def __init__(self, conversation_id: _Optional[str] = ...) -> None: ...

class AuthorizedToolDescriptor(_message.Message):
    __slots__ = ("tool_id", "version", "display_description", "arguments_schema_json", "requires_approval")
    TOOL_ID_FIELD_NUMBER: _ClassVar[int]
    VERSION_FIELD_NUMBER: _ClassVar[int]
    DISPLAY_DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    ARGUMENTS_SCHEMA_JSON_FIELD_NUMBER: _ClassVar[int]
    REQUIRES_APPROVAL_FIELD_NUMBER: _ClassVar[int]
    tool_id: str
    version: str
    display_description: str
    arguments_schema_json: str
    requires_approval: bool
    def __init__(self, tool_id: _Optional[str] = ..., version: _Optional[str] = ..., display_description: _Optional[str] = ..., arguments_schema_json: _Optional[str] = ..., requires_approval: _Optional[bool] = ...) -> None: ...

class ListAuthorizedToolsResponse(_message.Message):
    __slots__ = ("tools",)
    TOOLS_FIELD_NUMBER: _ClassVar[int]
    tools: _containers.RepeatedCompositeFieldContainer[AuthorizedToolDescriptor]
    def __init__(self, tools: _Optional[_Iterable[_Union[AuthorizedToolDescriptor, _Mapping]]] = ...) -> None: ...

class ExecuteAuthorizedToolRequest(_message.Message):
    __slots__ = ("tool_id", "tool_version", "idempotency_key", "approved_action_id", "arguments")
    TOOL_ID_FIELD_NUMBER: _ClassVar[int]
    TOOL_VERSION_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    APPROVED_ACTION_ID_FIELD_NUMBER: _ClassVar[int]
    ARGUMENTS_FIELD_NUMBER: _ClassVar[int]
    tool_id: str
    tool_version: str
    idempotency_key: str
    approved_action_id: str
    arguments: _struct_pb2.Struct
    def __init__(self, tool_id: _Optional[str] = ..., tool_version: _Optional[str] = ..., idempotency_key: _Optional[str] = ..., approved_action_id: _Optional[str] = ..., arguments: _Optional[_Union[_struct_pb2.Struct, _Mapping]] = ...) -> None: ...

class ExecuteAuthorizedToolResponse(_message.Message):
    __slots__ = ("status", "result", "evidence_reference", "error_code")
    class Status(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        STATUS_UNSPECIFIED: _ClassVar[ExecuteAuthorizedToolResponse.Status]
        STATUS_PENDING: _ClassVar[ExecuteAuthorizedToolResponse.Status]
        STATUS_COMPLETED: _ClassVar[ExecuteAuthorizedToolResponse.Status]
        STATUS_REJECTED: _ClassVar[ExecuteAuthorizedToolResponse.Status]
        STATUS_FAILED: _ClassVar[ExecuteAuthorizedToolResponse.Status]
        STATUS_UNKNOWN: _ClassVar[ExecuteAuthorizedToolResponse.Status]
    STATUS_UNSPECIFIED: ExecuteAuthorizedToolResponse.Status
    STATUS_PENDING: ExecuteAuthorizedToolResponse.Status
    STATUS_COMPLETED: ExecuteAuthorizedToolResponse.Status
    STATUS_REJECTED: ExecuteAuthorizedToolResponse.Status
    STATUS_FAILED: ExecuteAuthorizedToolResponse.Status
    STATUS_UNKNOWN: ExecuteAuthorizedToolResponse.Status
    STATUS_FIELD_NUMBER: _ClassVar[int]
    RESULT_FIELD_NUMBER: _ClassVar[int]
    EVIDENCE_REFERENCE_FIELD_NUMBER: _ClassVar[int]
    ERROR_CODE_FIELD_NUMBER: _ClassVar[int]
    status: ExecuteAuthorizedToolResponse.Status
    result: _struct_pb2.Struct
    evidence_reference: str
    error_code: str
    def __init__(self, status: _Optional[_Union[ExecuteAuthorizedToolResponse.Status, str]] = ..., result: _Optional[_Union[_struct_pb2.Struct, _Mapping]] = ..., evidence_reference: _Optional[str] = ..., error_code: _Optional[str] = ...) -> None: ...
