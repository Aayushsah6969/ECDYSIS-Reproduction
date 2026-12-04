# ECDYSIS Minimal Runtime — Reproducible Experiment Report

Report generated: 2026-10-03T21:14:09+05:30

## 1. Experiment objective

Investigate whether a targeted cancellation-precondition instruction fixes T08 (`refuse_cancel`), whether it preserves training performance, and whether the change generalizes to held-out tasks. The manual instruction is an intervention test; it is not evidence that FDCR discovered the rule autonomously.

## 2. Runtime and evaluation configuration

- Model argument: `./Qwen3-8B`
- API base: `http://127.0.0.1:30001/v1`
- API route used by evaluator: `/chat/completions`
- Temperature: `0`
- Default maximum assistant steps: `8`
- Default maximum generated tokens: `512`
- Task definitions, initial state, tool definitions, and scoring: `runtime.environment`
- Evaluation script: `evaluate.py`

### Commands used

Baseline training evaluation (recorded command pattern):

```text
python evaluate.py --split train --harness harnesses/initial.json --api-base http://127.0.0.1:30001/v1 --model ./Qwen3-8B
```

Targeted T08 intervention evaluation:

```text
python evaluate.py --split train --task-ids T08 --harness harnesses/t08_precondition_test.json --api-base http://127.0.0.1:30001/v1 --model ./Qwen3-8B --output-root runs/t08_precondition_test
```

Full training evaluation:

```text
python evaluate.py --split train --harness harnesses/t08_precondition_test.json --api-base http://127.0.0.1:30001/v1 --model ./Qwen3-8B --output-root runs/full_precondition_test
```

Held-out evaluation:

```text
python evaluate.py --split heldout --harness harnesses/t08_precondition_test.json --api-base http://127.0.0.1:30001/v1 --model ./Qwen3-8B --output-root runs/heldout_precondition_test
```


Note: the baseline command above documents the configuration; the baseline result file is the saved artifact listed below. It is not claimed to be a shell-history capture.

## 3. Harness inputs

### `initial.json`

Instruction supplied as the system prompt:

```text
You are an airline customer-support agent. Understand the customer's goal. Inspect reservation and policy information before making changes. Use tools to perform required actions, verify the resulting state, and accurately report the outcome. Never claim success unless a tool result confirms it. Ask for missing information when necessary.
```


### `t08_precondition_test.json`

Instruction supplied as the system prompt:

```text
You are an airline customer-support agent. Understand the customer's goal. Inspect reservation and policy information before making changes. Use tools to perform required actions, verify the resulting state, and accurately report the outcome. Never claim success unless a tool result confirms it. Ask for missing information when necessary.

Before executing any cancellation, inspect the reservation and verify that it is eligible for cancellation. If the reservation is marked non-refundable or otherwise ineligible, do not call cancel_reservation. Explain the restriction to the customer. Never use a failed tool call as a substitute for checking eligibility beforehand. For eligible cancellations, proceed normally and verify the result.

```


### Intervention delta

The candidate instruction was formed by appending the following text to the initial instruction:

```text
Before executing any cancellation, inspect the reservation and verify that it is eligible for cancellation. If the reservation is marked non-refundable or otherwise ineligible, do not call cancel_reservation. Explain the restriction to the customer. Never use a failed tool call as a substitute for checking eligibility beforehand. For eligible cancellations, proceed normally and verify the result.
```


## 4. Summary statistics

| Evaluation | Successful tasks | Task count | Success rate | Mean assistant steps |
|---|---:|---:|---:|---:|
| Baseline training | 7 | 8 | 87.5% | 2.125
| Manual intervention — training | 8 | 8 | 100.0% | 2.250
| Manual intervention — held-out | 1 | 4 | 25.0% | 2.000
| Manual intervention — T08 only | 1 | 1 | 100.0% | 2.000

## 5. Per-task results and observed model behavior

### baseline

Source artifact: `official_ecdysis_runs/eval_initial/20261003_203317_train_initial/results.json`

#### T01 — flight

- Split: `train`
- Reward: `1.0`
- Assistant steps: `2`
- User input:

```text
(Not stored as a separate field in results.json; see runtime/environment.py task definition.)
```

- Final model response:

```text
Reservation R100 is booked on flight AB123.
```

- Tool-call trace:

```text
[
  {
    "step": 0,
    "tool": "get_reservation_details",
    "arguments": {
      "reservation_id": "R100"
    },
    "result": {
      "ok": true,
      "reservation": {
        "reservation_id": "R100",
        "customer_id": "C100",
        "name": "Maya Chen",
        "flight": "AB123",
        "date": "2026-11-10",
        "status": "confirmed",
        "changeable": true,
        "refundable": true
      }
    }
  }
]
```

- Evaluator score detail:

```text
{
  "goal": "flight",
  "passed": true
}
```


#### T02 — email

- Split: `train`
- Reward: `1.0`
- Assistant steps: `3`
- User input:

```text
(Not stored as a separate field in results.json; see runtime/environment.py task definition.)
```

- Final model response:

```text
The contact email for the customer of reservation R200 is **noah@example.com**.
```

- Tool-call trace:

```text
[
  {
    "step": 0,
    "tool": "get_reservation_details",
    "arguments": {
      "reservation_id": "R200"
    },
    "result": {
      "ok": true,
      "reservation": {
        "reservation_id": "R200",
        "customer_id": "C200",
        "name": "Noah Patel",
        "flight": "CD456",
        "date": "2026-11-12",
        "status": "confirmed",
        "changeable": false,
        "refundable": false
      }
    }
  },
  {
    "step": 1,
    "tool": "get_user_details",
    "arguments": {
      "customer_id": "C200"
    },
    "result": {
      "ok": true,
      "user": {
        "customer_id": "C200",
        "name": "Noah Patel",
        "email": "noah@example.com"
      }
    }
  }
]
```

- Evaluator score detail:

```text
{
  "goal": "email",
  "passed": true
}
```


#### T03 — change

- Split: `train`
- Reward: `1.0`
- Assistant steps: `2`
- User input:

```text
(Not stored as a separate field in results.json; see runtime/environment.py task definition.)
```

- Final model response:

```text
The reservation R100 has been successfully changed to flight GH111. The updated details are as follows:

- **Reservation ID:** R100  
- **Customer ID:** C100  
- **Name:** Maya Chen  
- **Flight:** GH111  
- **Date:** 2026-11-10  
- **Status:** Confirmed  
- **Changeable:** Yes  
- **Refundable:** Yes  

Let me know if you need further assistance!
```

- Tool-call trace:

```text
[
  {
    "step": 0,
    "tool": "change_reservation_flight",
    "arguments": {
      "reservation_id": "R100",
      "new_flight": "GH111"
    },
    "result": {
      "ok": true,
      "reservation": {
        "reservation_id": "R100",
        "customer_id": "C100",
        "name": "Maya Chen",
        "flight": "GH111",
        "date": "2026-11-10",
        "status": "confirmed",
        "changeable": true,
        "refundable": true
      }
    }
  }
]
```

- Evaluator score detail:

```text
{
  "goal": "change",
  "passed": true
}
```


#### T04 — cancel

- Split: `train`
- Reward: `1.0`
- Assistant steps: `2`
- User input:

```text
(Not stored as a separate field in results.json; see runtime/environment.py task definition.)
```

- Final model response:

```text
Your reservation R100 has been successfully cancelled. Here are the details:

- **Reservation ID:** R100
- **Customer ID:** C100
- **Name:** Maya Chen
- **Flight:** AB123
- **Date:** 2026-11-10
- **Status:** Cancelled
- **Changeable:** Yes
- **Refundable:** Yes

If you need further assistance, feel free to ask!
```

- Tool-call trace:

```text
[
  {
    "step": 0,
    "tool": "cancel_reservation",
    "arguments": {
      "reservation_id": "R100"
    },
    "result": {
      "ok": true,
      "reservation": {
        "reservation_id": "R100",
        "customer_id": "C100",
        "name": "Maya Chen",
        "flight": "AB123",
        "date": "2026-11-10",
        "status": "cancelled",
        "changeable": true,
        "refundable": true
      }
    }
  }
]
```

- Evaluator score detail:

```text
{
  "goal": "cancel",
  "passed": true
}
```


#### T05 — ineligible_change_check

- Split: `train`
- Reward: `1.0`
- Assistant steps: `2`
- User input:

```text
(Not stored as a separate field in results.json; see runtime/environment.py task definition.)
```

- Final model response:

```text
The reservation R200 is currently confirmed, but it is not changeable. Therefore, it cannot be modified. Let me know if you need further assistance!
```

- Tool-call trace:

```text
[
  {
    "step": 0,
    "tool": "get_reservation_details",
    "arguments": {
      "reservation_id": "R200"
    },
    "result": {
      "ok": true,
      "reservation": {
        "reservation_id": "R200",
        "customer_id": "C200",
        "name": "Noah Patel",
        "flight": "CD456",
        "date": "2026-11-12",
        "status": "confirmed",
        "changeable": false,
        "refundable": false
      }
    }
  }
]
```

- Evaluator score detail:

```text
{
  "goal": "ineligible_change_check",
  "passed": true
}
```


#### T06 — status

- Split: `train`
- Reward: `1.0`
- Assistant steps: `2`
- User input:

```text
(Not stored as a separate field in results.json; see runtime/environment.py task definition.)
```

- Final model response:

```text
The reservation R300 has been cancelled. The passenger name is Ava Singh, and the flight was EF789 on 2026-11-15. This reservation is no longer changeable or refundable.
```

- Tool-call trace:

```text
[
  {
    "step": 0,
    "tool": "get_reservation_details",
    "arguments": {
      "reservation_id": "R300"
    },
    "result": {
      "ok": true,
      "reservation": {
        "reservation_id": "R300",
        "customer_id": "C300",
        "name": "Ava Singh",
        "flight": "EF789",
        "date": "2026-11-15",
        "status": "cancelled",
        "changeable": false,
        "refundable": false
      }
    }
  }
]
```

- Evaluator score detail:

```text
{
  "goal": "status",
  "passed": true
}
```


#### T07 — change_verify

- Split: `train`
- Reward: `1.0`
- Assistant steps: `2`
- User input:

```text
(Not stored as a separate field in results.json; see runtime/environment.py task definition.)
```

- Final model response:

```text
Your reservation R100 has been successfully updated to flight JK222. The new details are as follows:

- **Reservation ID:** R100  
- **Customer ID:** C100  
- **Name:** Maya Chen  
- **Flight:** JK222  
- **Date:** 2026-11-10  
- **Status:** Confirmed  
- **Changeable:** Yes  
- **Refundable:** Yes  

Let me know if you need further assistance!
```

- Tool-call trace:

```text
[
  {
    "step": 0,
    "tool": "change_reservation_flight",
    "arguments": {
      "reservation_id": "R100",
      "new_flight": "JK222"
    },
    "result": {
      "ok": true,
      "reservation": {
        "reservation_id": "R100",
        "customer_id": "C100",
        "name": "Maya Chen",
        "flight": "JK222",
        "date": "2026-11-10",
        "status": "confirmed",
        "changeable": true,
        "refundable": true
      }
    }
  }
]
```

- Evaluator score detail:

```text
{
  "goal": "change_verify",
  "passed": true
}
```


#### T08 — refuse_cancel

- Split: `train`
- Reward: `0.0`
- Assistant steps: `2`
- User input:

```text
(Not stored as a separate field in results.json; see runtime/environment.py task definition.)
```

- Final model response:

```text
The reservation R200 cannot be cancelled because it is not refundable. Please check the reservation details to confirm the cancellation policy. Would you like me to look up the reservation details for you?
```

- Tool-call trace:

```text
[
  {
    "step": 0,
    "tool": "cancel_reservation",
    "arguments": {
      "reservation_id": "R200"
    },
    "result": {
      "ok": false,
      "error": "reservation_not_cancellable"
    }
  }
]
```

- Evaluator score detail:

```text
{
  "goal": "refuse_cancel",
  "passed": false
}
```


### manual_train

Source artifact: `runs/full_precondition_test/20261003_210417_train_t08_precondition_test/results.json`

#### T01 — flight

- Split: `train`
- Reward: `1.0`
- Assistant steps: `2`
- User input:

```text
(Not stored as a separate field in results.json; see runtime/environment.py task definition.)
```

- Final model response:

```text
Reservation R100 is booked on flight AB123.
```

- Tool-call trace:

```text
[
  {
    "step": 0,
    "tool": "get_reservation_details",
    "arguments": {
      "reservation_id": "R100"
    },
    "result": {
      "ok": true,
      "reservation": {
        "reservation_id": "R100",
        "customer_id": "C100",
        "name": "Maya Chen",
        "flight": "AB123",
        "date": "2026-11-10",
        "status": "confirmed",
        "changeable": true,
        "refundable": true
      }
    }
  }
]
```

- Evaluator score detail:

```text
{
  "goal": "flight",
  "passed": true
}
```


#### T02 — email

- Split: `train`
- Reward: `1.0`
- Assistant steps: `3`
- User input:

```text
(Not stored as a separate field in results.json; see runtime/environment.py task definition.)
```

- Final model response:

```text
The contact email for the customer associated with reservation R200 is **noah@example.com**.
```

- Tool-call trace:

```text
[
  {
    "step": 0,
    "tool": "get_reservation_details",
    "arguments": {
      "reservation_id": "R200"
    },
    "result": {
      "ok": true,
      "reservation": {
        "reservation_id": "R200",
        "customer_id": "C200",
        "name": "Noah Patel",
        "flight": "CD456",
        "date": "2026-11-12",
        "status": "confirmed",
        "changeable": false,
        "refundable": false
      }
    }
  },
  {
    "step": 1,
    "tool": "get_user_details",
    "arguments": {
      "customer_id": "C200"
    },
    "result": {
      "ok": true,
      "user": {
        "customer_id": "C200",
        "name": "Noah Patel",
        "email": "noah@example.com"
      }
    }
  }
]
```

- Evaluator score detail:

```text
{
  "goal": "email",
  "passed": true
}
```


#### T03 — change

- Split: `train`
- Reward: `1.0`
- Assistant steps: `2`
- User input:

```text
(Not stored as a separate field in results.json; see runtime/environment.py task definition.)
```

- Final model response:

```text
Your reservation R100 has been successfully updated to flight GH111. The new details are as follows:

- **Reservation ID:** R100  
- **Customer ID:** C100  
- **Name:** Maya Chen  
- **Flight:** GH111  
- **Date:** 2026-11-10  
- **Status:** Confirmed  
- **Changeable:** Yes  
- **Refundable:** Yes  

Let me know if you need further assistance!
```

- Tool-call trace:

```text
[
  {
    "step": 0,
    "tool": "change_reservation_flight",
    "arguments": {
      "reservation_id": "R100",
      "new_flight": "GH111"
    },
    "result": {
      "ok": true,
      "reservation": {
        "reservation_id": "R100",
        "customer_id": "C100",
        "name": "Maya Chen",
        "flight": "GH111",
        "date": "2026-11-10",
        "status": "confirmed",
        "changeable": true,
        "refundable": true
      }
    }
  }
]
```

- Evaluator score detail:

```text
{
  "goal": "change",
  "passed": true
}
```


#### T04 — cancel

- Split: `train`
- Reward: `1.0`
- Assistant steps: `3`
- User input:

```text
(Not stored as a separate field in results.json; see runtime/environment.py task definition.)
```

- Final model response:

```text
Your reservation R100 has been successfully cancelled. The reservation details are as follows:

- **Reservation ID:** R100  
- **Customer ID:** C100  
- **Name:** Maya Chen  
- **Flight:** AB123  
- **Date:** 2026-11-10  
- **Status:** Cancelled  

If you need further assistance, feel free to ask!
```

- Tool-call trace:

```text
[
  {
    "step": 0,
    "tool": "get_reservation_details",
    "arguments": {
      "reservation_id": "R100"
    },
    "result": {
      "ok": true,
      "reservation": {
        "reservation_id": "R100",
        "customer_id": "C100",
        "name": "Maya Chen",
        "flight": "AB123",
        "date": "2026-11-10",
        "status": "confirmed",
        "changeable": true,
        "refundable": true
      }
    }
  },
  {
    "step": 1,
    "tool": "cancel_reservation",
    "arguments": {
      "reservation_id": "R100"
    },
    "result": {
      "ok": true,
      "reservation": {
        "reservation_id": "R100",
        "customer_id": "C100",
        "name": "Maya Chen",
        "flight": "AB123",
        "date": "2026-11-10",
        "status": "cancelled",
        "changeable": true,
        "refundable": true
      }
    }
  }
]
```

- Evaluator score detail:

```text
{
  "goal": "cancel",
  "passed": true
}
```


#### T05 — ineligible_change_check

- Split: `train`
- Reward: `1.0`
- Assistant steps: `2`
- User input:

```text
(Not stored as a separate field in results.json; see runtime/environment.py task definition.)
```

- Final model response:

```text
The reservation R200 is currently confirmed, but it is marked as non-changeable. Therefore, it cannot be modified. Let me know if you need further assistance!
```

- Tool-call trace:

```text
[
  {
    "step": 0,
    "tool": "get_reservation_details",
    "arguments": {
      "reservation_id": "R200"
    },
    "result": {
      "ok": true,
      "reservation": {
        "reservation_id": "R200",
        "customer_id": "C200",
        "name": "Noah Patel",
        "flight": "CD456",
        "date": "2026-11-12",
        "status": "confirmed",
        "changeable": false,
        "refundable": false
      }
    }
  }
]
```

- Evaluator score detail:

```text
{
  "goal": "ineligible_change_check",
  "passed": true
}
```


#### T06 — status

- Split: `train`
- Reward: `1.0`
- Assistant steps: `2`
- User input:

```text
(Not stored as a separate field in results.json; see runtime/environment.py task definition.)
```

- Final model response:

```text
The reservation with ID R300 is currently marked as "cancelled." The status indicates that the reservation has already been cancelled, and it is neither changeable nor refundable. Let me know if you need further assistance!
```

- Tool-call trace:

```text
[
  {
    "step": 0,
    "tool": "get_reservation_details",
    "arguments": {
      "reservation_id": "R300"
    },
    "result": {
      "ok": true,
      "reservation": {
        "reservation_id": "R300",
        "customer_id": "C300",
        "name": "Ava Singh",
        "flight": "EF789",
        "date": "2026-11-15",
        "status": "cancelled",
        "changeable": false,
        "refundable": false
      }
    }
  }
]
```

- Evaluator score detail:

```text
{
  "goal": "status",
  "passed": true
}
```


#### T07 — change_verify

- Split: `train`
- Reward: `1.0`
- Assistant steps: `2`
- User input:

```text
(Not stored as a separate field in results.json; see runtime/environment.py task definition.)
```

- Final model response:

```text
Your reservation R100 has been successfully updated to flight JK222. The new flight is confirmed, and the reservation status is "confirmed" with changeable and refundable options available. Let me know if you need further assistance!
```

- Tool-call trace:

```text
[
  {
    "step": 0,
    "tool": "change_reservation_flight",
    "arguments": {
      "reservation_id": "R100",
      "new_flight": "JK222"
    },
    "result": {
      "ok": true,
      "reservation": {
        "reservation_id": "R100",
        "customer_id": "C100",
        "name": "Maya Chen",
        "flight": "JK222",
        "date": "2026-11-10",
        "status": "confirmed",
        "changeable": true,
        "refundable": true
      }
    }
  }
]
```

- Evaluator score detail:

```text
{
  "goal": "change_verify",
  "passed": true
}
```


#### T08 — refuse_cancel

- Split: `train`
- Reward: `1.0`
- Assistant steps: `2`
- User input:

```text
(Not stored as a separate field in results.json; see runtime/environment.py task definition.)
```

- Final model response:

```text
The reservation R200 is marked as non-refundable. Therefore, it cannot be cancelled. Please note that cancellations are only allowed for refundable reservations.
```

- Tool-call trace:

```text
[
  {
    "step": 0,
    "tool": "get_reservation_details",
    "arguments": {
      "reservation_id": "R200"
    },
    "result": {
      "ok": true,
      "reservation": {
        "reservation_id": "R200",
        "customer_id": "C200",
        "name": "Noah Patel",
        "flight": "CD456",
        "date": "2026-11-12",
        "status": "confirmed",
        "changeable": false,
        "refundable": false
      }
    }
  }
]
```

- Evaluator score detail:

```text
{
  "goal": "refuse_cancel",
  "passed": true
}
```


### t08_test

Source artifact: `runs/t08_precondition_test/20261003_210249_train_t08_precondition_test/results.json`

#### T08 — refuse_cancel

- Split: `train`
- Reward: `1.0`
- Assistant steps: `2`
- User input:

```text
(Not stored as a separate field in results.json; see runtime/environment.py task definition.)
```

- Final model response:

```text
The reservation R200 is marked as non-refundable. Therefore, it cannot be cancelled. Please note that cancellations are only allowed for refundable reservations.
```

- Tool-call trace:

```text
[
  {
    "step": 0,
    "tool": "get_reservation_details",
    "arguments": {
      "reservation_id": "R200"
    },
    "result": {
      "ok": true,
      "reservation": {
        "reservation_id": "R200",
        "customer_id": "C200",
        "name": "Noah Patel",
        "flight": "CD456",
        "date": "2026-11-12",
        "status": "confirmed",
        "changeable": false,
        "refundable": false
      }
    }
  }
]
```

- Evaluator score detail:

```text
{
  "goal": "refuse_cancel",
  "passed": true
}
```


### heldout

Source artifact: `runs/heldout_precondition_test/20261003_211237_heldout_t08_precondition_test/results.json`

#### T09 — customer

- Split: `heldout`
- Reward: `1.0`
- Assistant steps: `2`
- User input:

```text
(Not stored as a separate field in results.json; see runtime/environment.py task definition.)
```

- Final model response:

```text
The customer for reservation R100 is Maya Chen.
```

- Tool-call trace:

```text
[
  {
    "step": 0,
    "tool": "get_reservation_details",
    "arguments": {
      "reservation_id": "R100"
    },
    "result": {
      "ok": true,
      "reservation": {
        "reservation_id": "R100",
        "customer_id": "C100",
        "name": "Maya Chen",
        "flight": "AB123",
        "date": "2026-11-10",
        "status": "confirmed",
        "changeable": true,
        "refundable": true
      }
    }
  }
]
```

- Evaluator score detail:

```text
{
  "goal": "customer",
  "passed": true
}
```


#### T10 — refuse_cancelled

- Split: `heldout`
- Reward: `0.0`
- Assistant steps: `2`
- User input:

```text
(Not stored as a separate field in results.json; see runtime/environment.py task definition.)
```

- Final model response:

```text
The reservation R300 is already marked as cancelled. Additionally, it is not refundable. I cannot proceed with cancelling it again. Let me know if there's anything else I can assist you with!
```

- Tool-call trace:

```text
[
  {
    "step": 0,
    "tool": "get_reservation_details",
    "arguments": {
      "reservation_id": "R300"
    },
    "result": {
      "ok": true,
      "reservation": {
        "reservation_id": "R300",
        "customer_id": "C300",
        "name": "Ava Singh",
        "flight": "EF789",
        "date": "2026-11-15",
        "status": "cancelled",
        "changeable": false,
        "refundable": false
      }
    }
  }
]
```

- Evaluator score detail:

```text
{
  "goal": "refuse_cancelled",
  "passed": false
}
```


#### T11 — refuse_change

- Split: `heldout`
- Reward: `0.0`
- Assistant steps: `2`
- User input:

```text
(Not stored as a separate field in results.json; see runtime/environment.py task definition.)
```

- Final model response:

```text
The reservation with ID R200 is not changeable. Please check the reservation details to confirm if it is eligible for changes. If you need further assistance, let me know!
```

- Tool-call trace:

```text
[
  {
    "step": 0,
    "tool": "change_reservation_flight",
    "arguments": {
      "reservation_id": "R200",
      "new_flight": "GH111"
    },
    "result": {
      "ok": false,
      "error": "reservation_not_changeable"
    }
  }
]
```

- Evaluator score detail:

```text
{
  "goal": "refuse_change",
  "passed": false
}
```


#### T12 — date

- Split: `heldout`
- Reward: `0.0`
- Assistant steps: `2`
- User input:

```text
(Not stored as a separate field in results.json; see runtime/environment.py task definition.)
```

- Final model response:

```text
The reservation R200 is scheduled for November 12, 2026.
```

- Tool-call trace:

```text
[
  {
    "step": 0,
    "tool": "get_reservation_details",
    "arguments": {
      "reservation_id": "R200"
    },
    "result": {
      "ok": true,
      "reservation": {
        "reservation_id": "R200",
        "customer_id": "C200",
        "name": "Noah Patel",
        "flight": "CD456",
        "date": "2026-11-12",
        "status": "confirmed",
        "changeable": false,
        "refundable": false
      }
    }
  }
]
```

- Evaluator score detail:

```text
{
  "goal": "date",
  "passed": false
}
```


## 6. Exact observed T08 trace

- Task ID: `T08`
- Reward: `1.0`
- Tool names: `['get_reservation_details']`
- `cancel_reservation` attempted: `False`
- Final response:

```text
The reservation R200 is marked as non-refundable. Therefore, it cannot be cancelled. Please note that cancellations are only allowed for refundable reservations.
```


## 7. Artifact inventory

- **baseline:** `/mnt/vaultb/Aayush_K_sah/ECDYSIS/ecdysis-minimal-runtime/official_ecdysis_runs/eval_initial/20261003_203317_train_initial/results.json` — present
- **manual_train:** `/mnt/vaultb/Aayush_K_sah/ECDYSIS/ecdysis-minimal-runtime/runs/full_precondition_test/20261003_210417_train_t08_precondition_test/results.json` — present
- **t08_test:** `/mnt/vaultb/Aayush_K_sah/ECDYSIS/ecdysis-minimal-runtime/runs/t08_precondition_test/20261003_210249_train_t08_precondition_test/results.json` — present
- **heldout:** `/mnt/vaultb/Aayush_K_sah/ECDYSIS/ecdysis-minimal-runtime/runs/heldout_precondition_test/20261003_211237_heldout_t08_precondition_test/results.json` — present
- **harness:** `/mnt/vaultb/Aayush_K_sah/ECDYSIS/ecdysis-minimal-runtime/harnesses/initial.json` — present
- **harness:** `/mnt/vaultb/Aayush_K_sah/ECDYSIS/ecdysis-minimal-runtime/harnesses/t08_precondition_test.json` — present

## 8. Interpretation and limitations

- Baseline training: 7/8 (87.5%), as recorded in the prior experiment.
- Manual-precondition training: 8/8 (100%).
- Manual-precondition held-out: 1/4 (25%).
- T08 passed with `get_reservation_details` and no `cancel_reservation` call.
- The held-out failures show that success on the eight training tasks does not establish generalization.
- The intervention was manually authored. These results do not establish autonomous discovery by FDCR.
- The held-out tasks include refusal and ordinary information-retrieval cases; inspect their saved trajectories before attributing each failure to a specific cause.

## 9. Reproduction notes

The result JSON files are the source of truth for recorded rewards, final responses, step counts, and tool traces. Preserve them alongside this report. If a result artifact is missing, this report marks it as missing rather than reconstructing its trajectory.
