# 입력·출력 예시

실제로 어떻게 쓰는지 보여 주는 예시입니다.

| 파일 | 내용 |
|---|---|
| `input-example.md` | 담당자가 가진 계획서 형태의 입력 |
| `output-example.md` | 그로부터 만들어진 보도자료 + 검수 결과 |
| `sample-input.txt` | `make_hwpx.py` 에 넣는 작성 내용 형식 |
| `sample-output.hwpx` | 위 입력으로 만들어진 공식 양식 파일 |

`sample-output.hwpx` 는 한글에서 열어 볼 수 있습니다.
서식(제목 24pt, 부제 14pt, 본문 휴먼명조 14pt, 머리말 표, 담당부서 표)이
양식 그대로 적용되어 있는지 확인해 보십시오.

## 직접 만들어 보기

```
cd scripts
python make_hwpx.py ../examples/sample-input.txt -o /tmp/test.hwpx
python validate_press_release.py /tmp/test.hwpx
```

> 예시에 나오는 인물·연락처는 실존하지 않는 가상의 값입니다.
