# 参与贡献

欢迎提 Issue 和 PR。改动不大，规矩也不多：

## 本地跑起来

```bash
git clone https://github.com/Eternity6136/xiaobu-pet.git
cd xiaobu-pet
pip install -e ".[dev]"
python -m xiaobu_pet
```

## 提交前

```bash
python -m unittest discover -s tests -v
```

- 行为逻辑的改动，请一并更新 `tests/test_brain.py`
- 新增台词/毛色不需要写测试，但请确认 `config.json` 缺键时仍能启动
- 涉及界面的改动，附一张截图会很有帮助

## 代码约定

- 不引入除 `pillow` 之外的运行时依赖（这是本项目的卖点）
- `brain.py` 不许 import `win32` / `app` —— 它要能在没有窗口的环境里跑测试
- 所有写给 Windows 的字符串（`.bat`、注册表值）保持 ASCII，中文放注释里都可能被 GBK 解析坏掉
- 提交信息用一句话说清「改了什么」，中英文都可以

## 想加新毛色？

改 `xiaobu_pet/art.py` 里的 `THEMES` 和 `app.py` 里的 `THEME_ORDER`，跑一遍 `python tools/preview.py` 看效果，附截图提 PR 就行。
