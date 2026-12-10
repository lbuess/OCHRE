"""The OCHRE judge: a fine-tuned language model that compares a candidate
radiology report with a reference and writes an analysis."""

import warnings

import torch
from tqdm import tqdm
from transformers import AutoModelForCausalLM, AutoTokenizer

from ochre import DEFAULT_MODEL
from ochre.prompt import clean_response, make_prompt
from ochre.results import build_results
from ochre.scoring import DEFAULT_WEIGHT


class OCHRE:
    """Score candidate radiology reports against reference reports.

        scorer = OCHRE("lbuess/OCHRE-8B")
        results = scorer(references, candidates)    # pandas DataFrame
        results["ochre_score"].mean()

    `model_name` is a Hugging Face hub id or a local path. `weight` is the
    abnormal-finding weight w of the score; the judge never sees it.

    Reports are read at full length and generation is greedy. An analysis may
    be `max_new_tokens` long; one that reaches this limit is incomplete, and a
    warning says so.
    """

    def __init__(
        self,
        model_name=DEFAULT_MODEL,
        batch_size=8,
        weight=DEFAULT_WEIGHT,
        max_new_tokens=4096,
        device=None,
    ):
        if not 0.0 <= float(weight) <= 1.0:
            raise ValueError(f"weight={weight} must lie in [0, 1]")
        self.model_name = model_name
        self.batch_size = batch_size
        self.weight = float(weight)
        self.max_new_tokens = max_new_tokens
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")

        on_gpu = str(self.device).startswith("cuda")
        self.model = AutoModelForCausalLM.from_pretrained(
            model_name,
            torch_dtype=torch.float16 if on_gpu else torch.float32,
            device_map={"": self.device},
            # Plain PyTorch layers: newer transformers versions otherwise swap in
            # compiled hub kernels, which need a C compiler and can change the
            # numerics.
            use_kernels=False,
        )
        self.model.eval()
        self.tokenizer = AutoTokenizer.from_pretrained(
            model_name, use_fast=True, padding_side="left"
        )

    def __call__(self, references, candidates, progress=True):
        """Judge every reference / candidate pair and return the result table."""
        references, candidates = list(references), list(candidates)
        if len(references) != len(candidates):
            raise ValueError(
                f"{len(references)} references but {len(candidates)} candidates"
            )
        prompts = [make_prompt(r, c) for r, c in zip(references, candidates)]
        analyses, incomplete = [], []
        starts = range(0, len(prompts), self.batch_size)
        for start in tqdm(starts, desc="OCHRE", disable=not progress):
            batch, cut = self._generate(prompts[start : start + self.batch_size])
            analyses.extend(batch)
            incomplete.extend(cut)
        self._warn_incomplete(incomplete)
        return build_results(references, candidates, analyses, self.weight)

    def generate(self, prompts):
        """The judge's analyses for a batch of prompts."""
        analyses, incomplete = self._generate(prompts)
        self._warn_incomplete(incomplete)
        return analyses

    def _warn_incomplete(self, incomplete):
        rows = [index for index, cut in enumerate(incomplete) if cut]
        if rows:
            listed = ", ".join(str(row) for row in rows[:10]) + (", ..." if len(rows) > 10 else "")
            warnings.warn(
                f"{len(rows)} of {len(incomplete)} analyses reached the generation limit "
                f"(max_new_tokens={self.max_new_tokens}) and are incomplete: row(s) {listed}. "
                "Their counts and scores are unreliable; raise max_new_tokens.",
                stacklevel=3,
            )

    @torch.inference_mode()
    def _generate(self, prompts):
        """The analyses for a batch of prompts, and for each whether it reached
        the generation limit before the judge ended it."""
        # enable_thinking=False makes the chat template emit the empty think
        # block the judges were fine-tuned with.
        chats = [
            self.tokenizer.apply_chat_template(
                [{"role": "user", "content": prompt}],
                tokenize=False,
                add_generation_prompt=True,
                enable_thinking=False,
            )
            for prompt in prompts
        ]
        inputs = self.tokenizer(chats, return_tensors="pt", padding=True).to(self.device)
        prompt_length = inputs["input_ids"].shape[1]

        # The prompt is never shortened. The analysis gets what is left of the
        # model's context, up to max_new_tokens.
        max_new_tokens = self.max_new_tokens
        context = getattr(self.model.config, "max_position_embeddings", None)
        if context:
            if prompt_length >= context:
                raise ValueError(
                    f"A prompt is {prompt_length} tokens long, but {self.model_name} "
                    f"can read {context}: the reports are too long for this judge."
                )
            max_new_tokens = min(max_new_tokens, context - prompt_length)

        outputs = self.model.generate(
            input_ids=inputs["input_ids"],
            attention_mask=inputs["attention_mask"],
            eos_token_id=[self.tokenizer.eos_token_id],
            pad_token_id=self.tokenizer.pad_token_id,
            max_new_tokens=max_new_tokens,
            # Greedy decoding; the sampling settings stored with the model are unused.
            do_sample=False,
            temperature=None,
            top_p=None,
            top_k=None,
        )
        generated = outputs[:, prompt_length:]
        # An analysis the judge ended contains the end-of-turn token.
        incomplete = (generated != self.tokenizer.eos_token_id).all(dim=1).tolist()
        responses = self.tokenizer.batch_decode(generated, skip_special_tokens=True)
        return [clean_response(response) for response in responses], incomplete
