# main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import random
import mysql.connector
from transformers import GPT2Tokenizer, GPT2LMHeadModel
import torch

app = FastAPI(title="Soal Budidaya Cabai GPT-2 API")

# Izinkan frontend akses (CORS)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Ganti dengan domain kamu kalau deploy
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Load GPT-2 sekali saja
tokenizer = GPT2Tokenizer.from_pretrained('gpt2')
model = GPT2LMHeadModel.from_pretrained('gpt2')
tokenizer.pad_token = tokenizer.eos_token

def db_conn():
    try:
        return mysql.connector.connect(
            host="localhost", user="root", password="", database="budidaya_cabai"
        )
    except:
        return None

def get_random_unique_topics(n=5):
    conn = db_conn()
    if not conn: return []
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT t.topic_name, e.explanation FROM topics t JOIN explanations e ON t.id = e.topic_id")
    all_topics = cur.fetchall()
    cur.close()
    conn.close()
    return random.sample(all_topics, min(n, len(all_topics)))

def get_fallback_options(topic_name):
    conn = db_conn()
    if not conn: return []
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT option_text, is_correct FROM fallback_options fo JOIN topics t ON fo.topic_id = t.id WHERE t.topic_name = %s", (topic_name,))
    data = cur.fetchall()
    cur.close()
    conn.close()
    return data

def generate_mcq(topic_name, explanation):
    starters = [
        f"Apa yang terbaik untuk {random.choice(['mendukung', 'meningkatkan', 'memastikan'])}",
        f"Manakah yang paling tepat untuk {random.choice(['mengatasi', 'mengoptimalkan', 'mengembangkan'])}",
        f"Bagaimana cara {random.choice(['menjaga', 'meningkatkan', 'mengatur'])}"
    ]
    input_text = f"{random.choice(starters)} {topic_name}"
    prompt = f"{input_text}\n- a.\n- b.\n- c.\n- d."

    try:
        inputs = tokenizer.encode(prompt, return_tensors='pt', truncation=True, max_length=512)
        outputs = model.generate(
            inputs, max_new_tokens=80, no_repeat_ngram_size=3,
            top_k=50, top_p=0.92, temperature=0.85, do_sample=True,
            pad_token_id=tokenizer.eos_token_id
        )
        text = tokenizer.decode(outputs[0], skip_special_tokens=True).strip()
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        stem = next((l for l in lines if '?' in l), f"{input_text}?")
        options = [l for l in lines if l.lower().startswith(('a.', 'b.', 'c.', 'd.'))]
    except:
        stem = f"{input_text}?"
        options = []

    if len(options) < 4:
        fb = get_fallback_options(topic_name)
        if fb:
            opts = [x['option_text'] for x in fb]
            correct = next((x['option_text'] for x in fb if x['is_correct']), opts[0])
        else:
            base = explanation.split('.')[0].strip()
            opts = [base + ".", "Mengabaikan perawatan.", "Tidak memberikan pupuk.", "Menanam terlalu rapat."]
            correct = base + "."
        random.shuffle(opts)
        options = [f"{chr(97+i)}. {o}" for i, o in enumerate(opts[:4])]
        correct = next((o.split('. ',1)[1] for o in options if correct in o), options[0].split('. ',1)[1])
    else:
        correct = explanation.split('.')[0].strip()
        correct = next((o.split('. ',1)[1] for o in options if correct.lower() in o.lower()), options[0].split('. ',1)[1])

    return {
        "question": stem,
        "options": [opt.split('. ',1)[1] for opt in options[:4]],
        "answer": correct
    }

@app.get("/generate-cabai-mcq")
async def generate_cabai_mcq():
    topics = get_random_unique_topics(5)
    if not topics:
        return {"error": "Database tidak terhubung atau kosong"}
    
    questions = []
    for item in topics:
        q = generate_mcq(item['topic_name'], item['explanation'])
        questions.append(q)
    
    return {"questions": questions}

# Jalankan dengan: uvicorn main:app --reload
ifια __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)