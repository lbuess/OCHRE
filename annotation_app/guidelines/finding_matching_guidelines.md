# Radiology Report Annotation Guidelines

## Ground Truth vs Prediction Matching Rules

### 1. Combined / Connected Findings

Connected findings in the report are counted as a **single match**.

**Example**

- **GT:** Normal heart size and mediastinum
- **Prediction:** Same description
- **Decision:** Count as **one matched finding**

### 2. Laterality Rules

If the **ground truth (GT) reports bilateral pathology**, a **unilateral
prediction is acceptable**. However, the reverse does **not** count as a match.

**Example 1**

- **GT:** Bilateral atelectasis
- **Prediction:** Atelectasis on the left side
- **Decision:** **Match**

**Example 2**

- **GT:** Atelectasis on the left side
- **Prediction:** Bilateral atelectasis
- **Decision:** **No match**

### 3. Device and Equipment Descriptions

#### 3.1 Acceptable Additions

If the GT lists a device and the prediction adds common descriptive details,
only the base finding should be labeled.

- **GT:** Pacemaker
- **Prediction:** Pacemaker with electrodes
- **Decision:** **Match** (Pacemaker)

#### 3.2 Clinically Relevant Differences

If the additional information changes the clinical interpretation, it does not
count as a match.

- **GT:** Shaldon catheter not central
- **Prediction:** Shaldon catheter in normal position
- **Decision:** **No match**

### 4. Positional Differences

#### 4.1 Minor Positional Differences

Small positional variations without clinical relevance are acceptable.

- **GT:** Tip in mid SVC
- **Prediction:** Tip in lower SVC
- **Decision:** **Match**

#### 4.2 Clinically Relevant Differences

Clinically meaningful positional differences do not count as matches.

- **GT:** Endotracheal tube at 6-7 cm
- **Prediction:** Endotracheal tube in standard position
- **Decision:** **No match**

### 5. Clinical Inference

#### 5.1 Acceptable Clinical Inference

Predictions may infer equivalent findings if they express the same clinical
meaning.

| Ground Truth | Prediction | Decision |
|---|---|---|
| No pneumothorax | Both lungs well expanded | Match |
| Hyperinflated lungs compatible with emphysema | Overexpanded lungs with flattened diaphragm suggesting COPD | Match |

#### 5.2 Unacceptable Clinical Inference

Predictions should not infer a specific diagnosis when the ground truth only
describes a nonspecific finding.

- **GT:** Pulmonary opacity
- **Prediction:** Atelectasis
- **Decision:** **No match**

### 6. Ambiguous Ground Truth

If the GT only states that findings are unchanged or ambiguous, predicted
findings should **not** be counted as matches.

- **GT:** Lung findings unchanged
- **Prediction:** Specific lung pathology described
- **Decision:** **No match**

### 7. Anatomical Location Errors

Major anatomical mislocalization does not count as a match.

- **GT:** Compression of upper lumbar vertebral bodies
- **Prediction:** Compression of lower thoracic spine
- **Decision:** **No match**

### 8. Semantically Similar Diagnoses

Related pathologies with similar clinical meaning may be considered matches.

- **GT:** Aspiration pneumonia
- **Prediction:** Infectious pneumonia in right lower lobe
- **Decision:** **Match**

### 9. Monitor and Support Devices

**Caution:** Monitor and support devices are not always described in detail in
ground truth reports. This should be considered when evaluating matches.

### 10. Multiple Devices

If the GT lists multiple devices, a prediction mentioning one specific device
can be acceptable.

**Example 1**

- **GT:** Three chest tubes present
- **Prediction:** Left chest tube
- **Decision:** **Match**

However:

**Example 2**

- **GT:** Left chest tube
- **Prediction:** Three chest tubes
- **Decision:** **No match**

### 11. Degenerative Changes

Some broader statements may be considered equivalent.

- **GT:** Degenerative changes
- **Prediction:** No acute osseous abnormality
- **Decision:** **Match**

These represent **annotation gray areas**.

### 12. Missing Context

Some mismatches may occur due to:

- Absence of previous imaging
- Missing clinical question
- Incomplete context in the report

### 13. Absence of Findings

Do not label the absence of a finding as a match unless it is explicitly stated
in the GT.

- **Prediction:** No pneumothorax
- **GT:** Pneumothorax not mentioned
- **Decision:** **No match**
