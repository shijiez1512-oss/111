import json
import time
import argparse
import os
import logging

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)


from utils import reserve, get_user_credentials

get_current_time = lambda action: (
    time.strftime("%H:%M:%S", time.localtime(time.time() + 8 * 3600))
    if action
    else time.strftime("%H:%M:%S", time.localtime(time.time()))
)
get_current_dayofweek = lambda action: (
    time.strftime("%A", time.localtime(time.time() + 8 * 3600))
    if action
    else time.strftime("%A", time.localtime(time.time()))
)


SLEEPTIME = 0.3  # 每次抢座的间隔
ENDTIME = "19:02:00"  # 根据学校的预约座位时间+1min即可

ENABLE_SLIDER = True  # 是否有滑块验证
MAX_ATTEMPT = 3  # 最大尝试次数
RESERVE_NEXT_DAY = False  # 预约明天而不是今天的


def create_logged_in_session(username, password):
    s = reserve(
        sleep_time=SLEEPTIME,
        max_attempt=MAX_ATTEMPT,
        enable_slider=ENABLE_SLIDER,
        reserve_next_day=RESERVE_NEXT_DAY,
    )

    s.get_login_status()

    login_ok, login_msg = s.login(username, password)

    if not login_ok:
        raise RuntimeError(f"学习通登录失败：{login_msg}")

    s.requests.headers.update({
        "Host": "office.chaoxing.com"
    })

    logging.info("学习通登录成功，Session 已创建")

    return s


def login_and_reserve(users, s, action, success_list=None):

    if success_list is None:
        success_list = [False] * len(users)

    current_dayofweek = get_current_dayofweek(action)

    for index, user in enumerate(users):

        times = user["time"]
        roomid = user["roomid"]
        seatid = user["seatid"]
        daysofweek = user["daysofweek"]

        # 判断今天是否需要预约
        if current_dayofweek not in daysofweek:
            continue

        # 已经预约成功的时间段不再重复提交
        if success_list[index]:
            continue

        logging.info(
            f"----------- {times} -- {seatid} try -----------"
        )

        # 直接使用传入的同一个 Session
        suc = s.submit(
            times,
            roomid,
            seatid,
            action
        )

        success_list[index] = bool(suc)

        if suc:
            logging.info(f"预约成功：{times}")
        else:
            logging.warning(f"预约失败：{times}")

    return success_list


def main(users, action=False):

    if not users:
        raise ValueError("预约配置为空")

    # 1. 读取账号密码
    if action:

        usernames, passwords = get_user_credentials(action)

        username_list = [
            x.strip() for x in (usernames or "").split(",") if x.strip()
        ]

        password_list = [
            x.strip() for x in (passwords or "").split(",") if x.strip()
        ]

        # 当前方案：三条预约任务共用一个账号
        if len(username_list) != 1 or len(password_list) != 1:
            raise ValueError(
                "单账号多时间段预约时，USERNAMES 和 PASSWORDS "
                "各只需要填写一组"
            )

        username = username_list[0]
        password = password_list[0]

    else:

        username = users[0]["username"]
        password = users[0]["password"]

        if any(
            user["username"] != username
            or user["password"] != password
            for user in users
        ):
            raise ValueError("多条预约记录必须使用同一个账号")

    # 2. 判断今天是否需要预约
    current_dayofweek = get_current_dayofweek(action)

    eligible_indices = [
        i for i, user in enumerate(users)
        if current_dayofweek in user["daysofweek"]
    ]

    today_reservation_num = len(eligible_indices)

    if today_reservation_num == 0:
        logging.info("今天没有需要预约的任务")
        return

    # 3. GitHub Actions 模式等待北京时间19:00
    if action:

        import datetime

        logging.info("GitHub Action 已启动，等待北京时间19:00")

        while True:

            now = datetime.datetime.utcnow() + datetime.timedelta(hours=8)

            if now.strftime("%H:%M:%S") >= "18:58:00":
                logging.info(
                    f"到达预约时间：{now.strftime('%H:%M:%S')}"
                )
                break

            time.sleep(0.3)

    # 4. 只创建一次 Session，只登录一次
    s = create_logged_in_session(username, password)

    # 5. 初始化三个预约任务的成功状态
    success_list = [False] * len(users)

    current_time = get_current_time(action)

    logging.info(
        f"开始预约，当前时间：{current_time}"
    )

    attempt_times = 0

    # 6. 反复尝试尚未成功的预约任务
    while current_time < ENDTIME:

        attempt_times += 1

        success_list = login_and_reserve(
            users,
            s,
            action,
            success_list
        )

        success_count = sum(
            success_list[i] for i in eligible_indices
        )

        logging.info(
            f"第{attempt_times}轮，"
            f"成功 {success_count}/{today_reservation_num}"
        )

        if success_count == today_reservation_num:
            logging.info("全部预约成功！")
            s.requests.close()
            return

        time.sleep(SLEEPTIME)

        current_time = get_current_time(action)

    logging.warning(
        f"预约时间结束，最终结果：{success_list}"
    )

    s.requests.close()


def debug(users, action=False):
    logging.info(
        f"Global settings: \nSLEEPTIME: {SLEEPTIME}\nENDTIME: {ENDTIME}\nENABLE_SLIDER: {ENABLE_SLIDER}\nRESERVE_NEXT_DAY: {RESERVE_NEXT_DAY}"
    )
    suc = False
    logging.info(f" Debug Mode start! , action {'on' if action else 'off'}")
    if action:
        usernames, passwords = get_user_credentials(action)
    current_dayofweek = get_current_dayofweek(action)
    for index, user in enumerate(users):
        username, password, times, roomid, seatid, daysofweek = user.values()
        if type(seatid) == str:
            seatid = [seatid]
        if action:
            username, password = (
                usernames.split(",")[index],
                passwords.split(",")[index],
            )
        if current_dayofweek not in daysofweek:
            logging.info("Today not set to reserve")
            continue
        logging.info(f"----------- {username} -- {times} -- {seatid} try -----------")
        s = reserve(
            sleep_time=SLEEPTIME,
            max_attempt=MAX_ATTEMPT,
            enable_slider=ENABLE_SLIDER,
            reserve_next_day=RESERVE_NEXT_DAY,
        )
        s.get_login_status()
        s.login(username, password)
        s.requests.headers.update({"Host": "office.chaoxing.com"})
        suc = s.submit(times, roomid, seatid, action)
        if suc:
            return


def get_roomid(args1, args2):
    username = input("请输入用户名：")
    password = input("请输入密码：")
    s = reserve(
        sleep_time=SLEEPTIME,
        max_attempt=MAX_ATTEMPT,
        enable_slider=ENABLE_SLIDER,
        reserve_next_day=RESERVE_NEXT_DAY,
    )
    s.get_login_status()
    s.login(username=username, password=password)
    s.requests.headers.update({"Host": "office.chaoxing.com"})
    encode = input("请输入deptldEnc：")
    s.roomid(encode)


if __name__ == "__main__":
    config_path = os.path.join(os.path.dirname(__file__), "config.json")
    parser = argparse.ArgumentParser(prog="Chao Xing seat auto reserve")
    parser.add_argument("-u", "--user", default=config_path, help="user config file")
    parser.add_argument(
        "-m",
        "--method",
        default="reserve",
        choices=["reserve", "debug", "room"],
        help="for debug",
    )
    parser.add_argument(
        "-a",
        "--action",
        action="store_true",
        help="use --action to enable in github action",
    )
    args = parser.parse_args()
    func_dict = {"reserve": main, "debug": debug, "room": get_roomid}
    with open(args.user, "r+") as data:
        usersdata = json.load(data)["reserve"]
    func_dict[args.method](usersdata, args.action)
