import os
import sys

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from config import STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG
from src import AirSimImageCaptureError, RealAirSimClient
import src.airsim_real as airsim_real


def print_pass(message):
    print(f"[PASS] {message}")


def print_fail(message, error=None):
    if error is None:
        print(f"[FAIL] {message}")
    else:
        print(f"[FAIL] {message}: {error}")


def run_case(case_name, case_fn):
    try:
        case_fn()
        print_pass(case_name)
        return True
    except Exception as error:
        print_fail(case_name, error)
        return False


def connected_client(fake_module):
    original_wait = airsim_real._wait_for_tcp_port
    airsim_real._wait_for_tcp_port = lambda *args, **kwargs: None
    try:
        client = RealAirSimClient(airsim_module=fake_module)
        client.connect()
    finally:
        airsim_real._wait_for_tcp_port = original_wait
    return client


def test_stage_2b_config_is_valid():
    config = STAGE_2B_AIRSIM_RGB_CAPTURE_CONFIG
    if config.camera_name != "front_center":
        raise RuntimeError(f"Expected front_center, got {config.camera_name}")
    if config.image_type_name != "Scene":
        raise RuntimeError(f"Expected Scene, got {config.image_type_name}")
    if config.pixels_as_float or config.compress or config.external_camera:
        raise RuntimeError("Stage 2B requires pixels_as_float=False, compress=False, external=False")
    if config.flip_vertical is not False:
        raise RuntimeError("CityEnviron Stage 2B output is expected to be upright with flip_vertical=False")
    if not config.output_filename.lower().endswith(".png"):
        raise RuntimeError("Expected PNG output filename")


def test_unconnected_capture_fails():
    try:
        RealAirSimClient().get_camera_image("front_center")
    except AirSimImageCaptureError:
        return
    raise RuntimeError("Expected AirSimImageCaptureError")


def test_empty_camera_name_fails():
    client = connected_client(FakeAirSimModule())
    try:
        client.get_camera_image("")
    except AirSimImageCaptureError:
        return
    raise RuntimeError("Expected AirSimImageCaptureError")


def test_image_request_parameters_are_correct():
    fake_module = FakeAirSimModule()
    client = connected_client(fake_module)
    client.get_camera_image("front_center")
    request = fake_module.last_client.last_requests[0]
    if request.camera_name != "front_center":
        raise RuntimeError(f"Unexpected camera name: {request.camera_name}")
    if request.image_type != fake_module.ImageType.Scene:
        raise RuntimeError("Expected ImageType.Scene")
    if request.pixels_as_float is not False or request.compress is not False:
        raise RuntimeError("Expected pixels_as_float=False and compress=False")
    if fake_module.last_client.last_external is not False:
        raise RuntimeError("Expected external=False")


def test_rgb_three_channel_conversion_is_correct():
    top = bytes([10, 20, 30, 40, 50, 60])
    bottom = bytes([70, 80, 90, 100, 110, 120])
    fake_module = FakeAirSimModule(response=FakeImageResponse(2, 2, top + bottom))
    client = connected_client(fake_module)
    frame = client.get_camera_image("front_center")
    if frame.image.mode != "RGB" or frame.image.size != (2, 2):
        raise RuntimeError("Expected RGB 2x2 image")
    if frame.image.getpixel((0, 0)) != (30, 20, 10):
        raise RuntimeError("Expected BGR raw bytes to decode to RGB")


def test_optional_vertical_flip_is_supported():
    top = bytes([10, 20, 30, 40, 50, 60])
    bottom = bytes([70, 80, 90, 100, 110, 120])
    fake_module = FakeAirSimModule(response=FakeImageResponse(2, 2, top + bottom))
    client = connected_client(fake_module)
    client.flip_vertical = True
    frame = client.get_camera_image("front_center")
    if frame.image.getpixel((0, 0)) != (90, 80, 70):
        raise RuntimeError("Expected optional vertical flip to move bottom row to top")


def test_rgba_four_channel_drops_alpha():
    top = bytes([1, 2, 3, 99, 4, 5, 6, 99])
    bottom = bytes([7, 8, 9, 99, 10, 11, 12, 99])
    fake_module = FakeAirSimModule(response=FakeImageResponse(2, 2, top + bottom))
    client = connected_client(fake_module)
    frame = client.get_camera_image("front_center")
    if frame.image.getpixel((0, 0)) != (3, 2, 1):
        raise RuntimeError("Expected BGRA alpha removal and BGR to RGB conversion")


def test_empty_response_list_fails():
    fake_module = FakeAirSimModule(responses=[])
    client = connected_client(fake_module)
    assert_capture_fails_without_increment(client)


def test_zero_dimensions_fail():
    fake_module = FakeAirSimModule(response=FakeImageResponse(0, 2, b"123"))
    client = connected_client(fake_module)
    assert_capture_fails_without_increment(client)


def test_empty_image_data_fails():
    fake_module = FakeAirSimModule(response=FakeImageResponse(2, 2, b""))
    client = connected_client(fake_module)
    assert_capture_fails_without_increment(client)


def test_bad_byte_count_fails():
    fake_module = FakeAirSimModule(response=FakeImageResponse(2, 2, b"12345"))
    client = connected_client(fake_module)
    assert_capture_fails_without_increment(client)


def test_frame_index_does_not_increase_on_failure():
    fake_module = FakeAirSimModule(response=FakeImageResponse(2, 2, b"bad"))
    client = connected_client(fake_module)
    assert_capture_fails_without_increment(client)


def test_two_successful_captures_have_indexes_one_and_two():
    fake_module = FakeAirSimModule()
    client = connected_client(fake_module)
    first = client.get_camera_image("front_center")
    second = client.get_camera_image("front_center")
    if (first.frame_index, second.frame_index) != (1, 2):
        raise RuntimeError(f"Unexpected frame indexes: {first.frame_index}, {second.frame_index}")


def test_camera_frame_contract_is_correct():
    fake_module = FakeAirSimModule()
    client = connected_client(fake_module)
    frame = client.get_camera_image("front_center")
    if frame.camera_name != "front_center":
        raise RuntimeError("Unexpected camera_name")
    if frame.width != 2 or frame.height != 2:
        raise RuntimeError("Unexpected dimensions")
    if frame.image.mode != "RGB":
        raise RuntimeError("Expected RGB Pillow image")


def test_no_control_api_side_effects():
    fake_module = FakeAirSimModule()
    client = connected_client(fake_module)
    client.get_camera_image("front_center")
    if fake_module.last_client.control_calls:
        raise RuntimeError(f"Unexpected control calls: {fake_module.last_client.control_calls}")


def test_stage_2a_get_drone_state_still_works():
    fake_module = FakeAirSimModule()
    client = connected_client(fake_module)
    state = client.get_drone_state()
    if state.position_xyz != (1.0, 2.0, 3.0):
        raise RuntimeError(f"Unexpected DroneState position: {state.position_xyz}")


def assert_capture_fails_without_increment(client):
    try:
        client.get_camera_image("front_center")
    except AirSimImageCaptureError:
        if client._frame_index != 0:
            raise RuntimeError("frame index increased after failed capture")
        return
    raise RuntimeError("Expected AirSimImageCaptureError")


class FakeAirSimModule:
    class ImageType:
        Scene = 0

    def __init__(self, response=None, responses=None):
        self.response = response or FakeImageResponse(2, 2, bytes(range(12)))
        self.responses = responses
        self.last_client = None

    def MultirotorClient(self, ip, port, timeout_value):
        self.last_client = FakeMultirotorClient(self)
        return self.last_client

    def ImageRequest(self, camera_name, image_type, pixels_as_float, compress):
        return FakeImageRequest(camera_name, image_type, pixels_as_float, compress)

    def to_eularian_angles(self, orientation):
        return 0.0, 0.0, 0.5


class FakeMultirotorClient:
    def __init__(self, module):
        self.module = module
        self.last_requests = None
        self.last_external = None
        self.control_calls = []

    def ping(self):
        return True

    def getMultirotorState(self, vehicle_name=""):
        return FakeState()

    def simGetImages(self, requests, vehicle_name="", external=False):
        self.last_requests = requests
        self.last_external = external
        if self.module.responses is not None:
            return self.module.responses
        return [self.module.response]

    def simGetCameraInfo(self, camera_name, vehicle_name="", external=False):
        return object()

    def enableApiControl(self, *args, **kwargs):
        self.control_calls.append(("enableApiControl", args, kwargs))

    def armDisarm(self, *args, **kwargs):
        self.control_calls.append(("armDisarm", args, kwargs))

    def reset(self):
        self.control_calls.append(("reset", (), {}))


class FakeImageRequest:
    def __init__(self, camera_name, image_type, pixels_as_float, compress):
        self.camera_name = camera_name
        self.image_type = image_type
        self.pixels_as_float = pixels_as_float
        self.compress = compress


class FakeImageResponse:
    def __init__(self, width, height, data, pixels_as_float=False):
        self.width = width
        self.height = height
        self.image_data_uint8 = data
        self.pixels_as_float = pixels_as_float


class FakeState:
    def __init__(self):
        self.kinematics_estimated = FakeKinematics()


class FakeKinematics:
    def __init__(self):
        self.position = FakePosition()
        self.orientation = FakeOrientation()


class FakePosition:
    x_val = 1.0
    y_val = 2.0
    z_val = 3.0


class FakeOrientation:
    yaw = 0.5


def main():
    cases = [
        ("Stage 2B config is valid", test_stage_2b_config_is_valid),
        ("unconnected capture fails", test_unconnected_capture_fails),
        ("empty camera name fails", test_empty_camera_name_fails),
        ("ImageRequest parameters are correct", test_image_request_parameters_are_correct),
        ("RGB three-channel conversion is correct", test_rgb_three_channel_conversion_is_correct),
        ("optional vertical flip is supported", test_optional_vertical_flip_is_supported),
        ("RGBA four-channel drops alpha", test_rgba_four_channel_drops_alpha),
        ("empty response list fails", test_empty_response_list_fails),
        ("zero dimensions fail", test_zero_dimensions_fail),
        ("empty image data fails", test_empty_image_data_fails),
        ("bad byte count fails", test_bad_byte_count_fails),
        ("frame index does not increase on failure", test_frame_index_does_not_increase_on_failure),
        ("two successful captures have indexes one and two", test_two_successful_captures_have_indexes_one_and_two),
        ("CameraFrame contract is correct", test_camera_frame_contract_is_correct),
        ("no control API side effects", test_no_control_api_side_effects),
        ("Stage 2A get_drone_state still works", test_stage_2a_get_drone_state_still_works),
    ]

    passed = 0
    failed = 0
    for case_name, case_fn in cases:
        if run_case(case_name, case_fn):
            passed += 1
        else:
            failed += 1

    print(f"[SUMMARY] {passed} passed, {failed} failed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
