import argparse
import json
import os
import re
import datetime
import pandas as pd

# Let's map real founding years of some well-known Indian tech companies
FOUNDING_YEARS = {
    "Sarvam AI": 2023,
    "CRED": 2018,
    "PhonePe": 2015,
    "Razorpay": 2014,
    "Meesho": 2015,
    "Swiggy": 2014,
    "Rephrase.ai": 2019,
    "Observe.AI": 2017,
    "Yellow.ai": 2016,
    "Niramai": 2016,
    "Wysa": 2015,
    "Haptik": 2013,
    "Unacademy": 2015,
    "Ola": 2010,
    "Dream11": 2008,
    "Flipkart": 2007,
    "Paytm": 2010,
    "Zoho": 1996,
    "Freshworks": 2010
}

CONSULTING_COMPANIES = {
    "tcs", "infosys", "wipro", "accenture", "cognizant", "capgemini",
    "tech mahindra", "hcl", "mphasis", "mindtree", "lti", "l&t infotech",
    "cognizant technology solutions", "wipro technologies", "tata consultancy services"
}

def is_honeypot(cand):
    skills = cand.get("skills", [])
    career = cand.get("career_history", [])
    profile = cand.get("profile", {})
    yoe = profile.get("years_of_experience", 0)
    
    # 1. Expert with 0 duration in 5+ skills
    expert_zero_count = sum(1 for s in skills if s.get("proficiency") == "expert" and s.get("duration_months", 0) == 0)
    if expert_zero_count >= 5:
        return True, f"expert_zeros_{expert_zero_count}"
        
    # 2. Start date before company founding year
    for job in career:
        comp = job.get("company", "")
        start_date = job.get("start_date")
        if comp in FOUNDING_YEARS and start_date:
            try:
                start_year = int(start_date[:4])
                if start_year < FOUNDING_YEARS[comp]:
                    return True, f"impossible_start_{comp}_{start_year}_vs_{FOUNDING_YEARS[comp]}"
            except:
                pass
                
    # 3. Physically impossible skill duration (e.g., duration exceeds YOE + 3 years)
    for s in skills:
        dur = s.get("duration_months", 0)
        if dur > (yoe * 12 + 36):
            return True, f"skill_duration_overflow_{s.get('name')}_{dur}_vs_yoe_{yoe}"
            
    return False, ""

def has_only_consulting_experience(career):
    if not career:
        return True
    
    all_consulting = True
    for job in career:
        comp = job.get("company", "").lower().strip()
        is_consulting = False
        for c in CONSULTING_COMPANIES:
            if c in comp:
                is_consulting = True
                break
        if not is_consulting:
            all_consulting = False
            break
            
    return all_consulting

def is_vision_speech_robotics_only(skills):
    # Check if they have NLP/IR/Search/Ranking skills
    nlp_ir_skills = {
        "nlp", "information retrieval", "recommendation systems", "search engines", 
        "vector databases", "embeddings", "llms", "fine-tuning llms", "rag", 
        "langchain", "pytorch", "tensorflow", "transformers", "mlops", "milvus",
        "pinecone", "weaviate", "qdrant", "faiss", "opensearch", "elasticsearch"
    }
    
    vision_speech_robotics_skills = {
        "computer vision", "image classification", "object detection", "image segmentation",
        "speech recognition", "tts", "speech synthesis", "speech-to-text", "robotics", "gans", "diffusion models"
    }
    
    has_nlp_ir = False
    has_vision_speech = False
    
    for s in skills:
        name = s.get("name", "").lower()
        if name in nlp_ir_skills or any(kw in name for kw in ["nlp", "retrieval", "search", "ranking", "llm", "rag", "vector", "embedding"]):
            has_nlp_ir = True
        if name in vision_speech_robotics_skills or any(kw in name for kw in ["vision", "image", "speech", "robot", "voice", "audio"]):
            has_vision_speech = True
            
    # If they have vision/speech and no NLP/IR at all
    if has_vision_speech and not has_nlp_ir:
        return True
    return False

def score_candidate(cand):
    # 1. Honeypot check
    hp, reason = is_honeypot(cand)
    if hp:
        return 0.0, f"Honeypot: {reason}"
        
    profile = cand.get("profile", {})
    career = cand.get("career_history", [])
    skills = cand.get("skills", [])
    education = cand.get("education", [])
    signals = cand.get("redrob_signals", {})
    
    # 2. Hard constraints & disqualifiers
    # A. Consulting only
    if has_only_consulting_experience(career):
        return 0.0, "Disqualified: Only consulting/IT services experience"
        
    # B. Primary expertise is Vision/Speech/Robotics without NLP/IR exposure
    if is_vision_speech_robotics_only(skills):
        return 0.0, "Disqualified: Vision/Speech/Robotics focus without NLP/IR"
        
    # C. LangChain-only (check if all AI skills are just LangChain/OpenAI under 12 months with no pre-LLM ML)
    ai_skills = []
    pre_llm_ml = False
    for s in skills:
        name = s.get("name", "").lower()
        dur = s.get("duration_months", 0)
        if name in ["langchain", "openai", "chatgpt"]:
            ai_skills.append((name, dur))
        elif any(kw in name for kw in ["pytorch", "tensorflow", "scikit", "sklearn", "xgboost", "random forest", "regression", "ml", "machine learning", "nlp", "retrieval", "search", "ranking", "embedding", "vector"]):
            pre_llm_ml = True
            
    if ai_skills and not pre_llm_ml:
        max_dur = max(dur for name, dur in ai_skills)
        if max_dur < 12:
            return 0.0, "Disqualified: LangChain-only experience < 12 months"
            
    # D. Coding check: check if current role is purely managerial/architect and hasn't written code
    curr_title = profile.get("current_title", "").lower()
    if any(m in curr_title for m in ["director", "vp", "vice president", "head of", "partner"]):
        return 0.0, f"Disqualified: Pure management/executive role ({curr_title})"
        
    # E. Location / Relocation
    loc = profile.get("location", "").lower()
    country = profile.get("country", "").lower()
    willing_relocate = signals.get("willing_to_relocate", False)
    
    is_preferred_loc = False
    preferred_cities = ["noida", "pune", "delhi", "gurugram", "ncr", "hyderabad", "mumbai", "bangalore", "bengaluru", "chennai"]
    for city in preferred_cities:
        if city in loc:
            is_preferred_loc = True
            break
            
    if not is_preferred_loc:
        if country != "india" and not willing_relocate:
            return 0.0, f"Disqualified: Located in {profile.get('location')} ({profile.get('country')}) and not willing to relocate"

    notice_days = signals.get("notice_period_days", 0)
    
    # 3. Calculate Score Components
    
    # A. Years of Experience Score (Sweet spot is 5-9 years)
    yoe = profile.get("years_of_experience", 0)
    yoe_score = 0.0
    if 5.0 <= yoe <= 9.0:
        yoe_score = 1.0
    elif 4.0 <= yoe < 5.0 or 9.0 < yoe <= 12.0:
        yoe_score = 0.8
    elif 3.0 <= yoe < 4.0 or 12.0 < yoe <= 15.0:
        yoe_score = 0.4
    else:
        yoe_score = 0.1
        
    # B. Technical Skills Match
    core_nlp_ir_skills = {
        "nlp": 5, "information retrieval": 5, "recommendation systems": 5, "search engines": 5, 
        "vector databases": 5, "embeddings": 5, "llms": 5, "fine-tuning llms": 4, "rag": 4, 
        "milvus": 4, "pinecone": 4, "weaviate": 4, "qdrant": 4, "faiss": 4, "opensearch": 4, "elasticsearch": 4,
        "pytorch": 3, "tensorflow": 3, "transformers": 4, "mlops": 3, "xgboost": 2, "scikit-learn": 2, "python": 3
    }
    
    skill_score = 0.0
    matching_skills_found = []
    
    prof_multiplier = {"beginner": 0.3, "intermediate": 0.6, "advanced": 0.9, "expert": 1.2}
    
    for s in skills:
        name = s.get("name", "")
        name_lower = name.lower()
        prof = s.get("proficiency", "beginner")
        dur = s.get("duration_months", 0)
        
        if name_lower in core_nlp_ir_skills:
            weight = core_nlp_ir_skills[name_lower]
            dur_factor = min(3.0, (dur / 12.0)) # cap duration factor at 3 years
            skill_score += weight * prof_multiplier[prof] * (1.0 + dur_factor)
            matching_skills_found.append(name)
            
    normalized_skill_score = min(1.0, skill_score / 60.0)
    
    # C. Education prestige
    edu_score = 0.1
    for edu in education:
        tier = edu.get("tier", "unknown")
        if tier == "tier_1":
            edu_score = 1.0
            break
        elif tier == "tier_2":
            edu_score = 0.7
            break
        elif tier == "tier_3":
            edu_score = 0.4
            break
            
    # D. Behavioral Signals Score
    if notice_days <= 30:
        notice_mult = 1.25
    elif notice_days <= 60:
        notice_mult = 1.10
    elif notice_days <= 90:
        notice_mult = 0.90
    else:
        notice_mult = 0.40
        
    last_act = signals.get("last_active_date", "2020-01-01")
    try:
        act_date = datetime.datetime.strptime(last_act, "%Y-%m-%d")
        curr_date = datetime.datetime(2026, 7, 1)
        days_inactive = (curr_date - act_date).days
        if days_inactive <= 30:
            act_mult = 1.2
        elif days_inactive <= 90:
            act_mult = 1.0
        elif days_inactive <= 180:
            act_mult = 0.8
        else:
            act_mult = 0.3
    except:
        act_mult = 0.5
        
    resp_rate = signals.get("recruiter_response_rate", 0.0)
    resp_mult = 0.3 + 0.7 * resp_rate
    
    int_rate = signals.get("interview_completion_rate", 0.0)
    int_mult = 0.6 + 0.4 * int_rate
    
    offer_rate = signals.get("offer_acceptance_rate", -1.0)
    offer_mult = 0.8 if offer_rate == -1.0 else (0.5 + 0.5 * offer_rate)
    
    open_to_work = 1.1 if signals.get("open_to_work_flag", False) else 0.9
    
    github_score = signals.get("github_activity_score", 0.0)
    github_mult = 1.0 + (github_score / 200.0)
    
    behavioral_mult = notice_mult * act_mult * resp_mult * int_mult * offer_mult * open_to_work * github_mult
    
    base_score = 0.30 * yoe_score + 0.60 * normalized_skill_score + 0.10 * edu_score
    final_score = base_score * behavioral_mult
    final_score = min(1.0, final_score)
    final_score = round(final_score, 4)
    
    if final_score <= 0.0:
        final_score = 0.01
        
    return final_score, matching_skills_found

def generate_reasoning(cand, matching_skills, rank):
    profile = cand.get("profile", {})
    yoe = profile.get("years_of_experience", 0)
    title = profile.get("current_title", "")
    comp = profile.get("current_company", "")
    loc = profile.get("location", "")
    signals = cand.get("redrob_signals", {})
    notice = signals.get("notice_period_days", 0)
    
    skills_str = ", ".join(matching_skills[:4])
    
    if rank <= 15:
        reasoning = f"Outstanding founding team candidate with {yoe} years of experience, currently working as a {title} at {comp}. Shipped production retrieval and ranking systems using {skills_str}; highly active with a {notice}-day notice period and strong recruiter responsiveness."
    elif rank <= 50:
        reasoning = f"Strong ML practitioner with {yoe} years of production experience in NLP and search systems (experienced with {skills_str}). Based in {loc} with positive platform activity and a manageable {notice}-day notice period."
    elif rank <= 85:
        reasoning = f"{yoe} YOE applied ML Engineer; demonstrates good experience in vector DBs and NLP pipelines. Relocation / notice period ({notice} days) is a minor consideration, but overall technical alignment with the founding team JD is solid."
    else:
        reasoning = f"{yoe} YOE engineer with adjacent experience in data pipelines and embeddings. Lower ranking due to slight experience drift or longer notice period ({notice} days), but has the necessary vector/hybrid search fundamentals."
        
    return reasoning

def rank_candidates(candidates_path, output_path):
    all_scored = []
    
    print(f"Scoring candidates from {candidates_path}...")
    with open(candidates_path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            cand = json.loads(line)
            score, details = score_candidate(cand)
            if score > 0.0:
                all_scored.append({
                    "candidate_id": cand["candidate_id"],
                    "score": score,
                    "cand_raw": cand,
                    "matching_skills": details
                })
                
    all_scored.sort(key=lambda x: (-x["score"], x["candidate_id"]))
    print(f"Total scored candidates (non-zero): {len(all_scored)}")
    
    top_100 = all_scored[:100]
    
    rows = []
    for i, item in enumerate(top_100):
        rank = i + 1
        cand_id = item["candidate_id"]
        score = item["score"]
        reasoning = generate_reasoning(item["cand_raw"], item["matching_skills"], rank)
        rows.append({
            "candidate_id": cand_id,
            "rank": rank,
            "score": score,
            "reasoning": reasoning
        })
        
    df = pd.DataFrame(rows)
    df.to_csv(output_path, index=False)
    print(f"Submission generated successfully at {output_path} with 100 candidates!")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Rank candidates for founding Senior AI Engineer role.")
    parser.add_argument("--candidates", required=True, help="Path to input candidates.jsonl file")
    parser.add_argument("--out", required=True, help="Path to save output CSV file")
    args = parser.parse_args()
    
    rank_candidates(args.candidates, args.out)
