const $ = id => document.getElementById(id);
let selectedVoice = null, currentJob = null, pollTimer = null, recorder = null, recordChunks = [];
const script = $("script");
function updateCounts(){
  const n = script.value.length;
  $("charCount").textContent = n.toLocaleString() + " characters";
  const chunks = Math.max(0, Math.ceil(n / 220));
  $("chunkCount").textContent = chunks.toLocaleString() + " chunks · approx. " + Math.max(1, Math.ceil(n / 850)) + " min";
}
script.addEventListener("input", updateCounts);
async function api(url, options={}) {
  const res = await fetch(url, options);
  const data = await res.json().catch(()=>({}));
  if (!res.ok) throw new Error(data.detail || "Request failed");
  return data;
}
async function uploadVoice(file){
  const fd = new FormData(); fd.append("file", file);
  const data = await api("/api/voices",{method:"POST",body:fd});
  selectedVoice = data.id;
  $("voiceStatus").textContent = "Voice sample ready: " + file.name;
  await refreshVoices();
}
$("voiceFile").addEventListener("change", async e=>{
  const f=e.target.files[0]; if(!f)return;
  try{await uploadVoice(f)}catch(err){$("voiceStatus").textContent=err.message}
});
$("recordBtn").addEventListener("click", async ()=>{
  if(recorder && recorder.state==="recording"){recorder.stop();return}
  try{
    const stream=await navigator.mediaDevices.getUserMedia({audio:true});
    recorder=new MediaRecorder(stream);recordChunks=[];
    recorder.ondataavailable=e=>recordChunks.push(e.data);
    recorder.onstop=async()=>{
      stream.getTracks().forEach(t=>t.stop());
      const blob=new Blob(recordChunks,{type:recorder.mimeType||"audio/webm"});
      const ext=blob.type.includes("ogg")?".ogg":".webm";
      try{await uploadVoice(new File([blob],"my-recording"+ext,{type:blob.type}))}
      catch(err){$("voiceStatus").textContent=err.message}
      $("recordLabel").textContent="Record voice";$("recordHint").textContent="Use your microphone";
    };
    recorder.start();$("recordLabel").textContent="Stop recording";$("recordHint").textContent="Recording… tap to finish";
  }catch(err){$("voiceStatus").textContent="Microphone permission unavailable: "+err.message}
});
async function refreshVoices(){
  const voices=await api("/api/voices");
  $("voiceList").innerHTML="";
  voices.forEach(v=>{
    const row=document.createElement("div");row.className="voice-item";
    row.innerHTML=`<span>◉ ${v.name} ${v.id===selectedVoice?"· selected":""}</span><button>Delete</button>`;
    row.querySelector("button").onclick=async()=>{await api("/api/voices/"+encodeURIComponent(v.id),{method:"DELETE"});if(selectedVoice===v.id)selectedVoice=null;await refreshVoices();$("voiceStatus").textContent="Voice sample deleted."};
    $("voiceList").appendChild(row);
  });
}
function fmtTime(s){if(s==null)return "Estimating time…";if(s<60)return `About ${s}s left`;return `About ${Math.floor(s/60)}m ${s%60}s left`}
async function pollJob(){
  if(!currentJob)return;
  try{
    const j=await api("/api/jobs/"+currentJob);
    $("progressPct").textContent=j.progress+"%";$("progressFill").style.width=j.progress+"%";
    $("chunkProgress").textContent=`${j.completed} / ${j.total} chunks`;
    $("jobState").textContent=j.status;$("jobStatus").textContent=j.error||"Your speech is being generated and saved locally.";
    $("eta").textContent=fmtTime(j.eta_seconds);
    if(j.status==="completed"){
      $("resultAudio").innerHTML=`<audio controls src="/api/jobs/${j.id}/audio"></audio><p><a class="download-link" href="/api/jobs/${j.id}/audio" download="voxora-${j.id}.mp3">↓ Download MP3</a></p>`;
      clearInterval(pollTimer);pollTimer=null;await refreshHistory();
    }else if(["error","cancelled"].includes(j.status)){clearInterval(pollTimer);pollTimer=null;await refreshHistory()}
    else if(j.status==="paused"){await refreshHistory()}
  }catch(e){$("jobStatus").textContent=e.message}
}
$("generateBtn").onclick=async()=>{
  if(!selectedVoice){alert("Upload or record your voice sample first.");return}
  if(!$("consent").checked){alert("Please confirm the voice permission checkbox.");return}
  if(!script.value.trim()){alert("Enter some text first.");return}
  $("generateBtn").disabled=true;
  try{
    const j=await api("/api/jobs",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({text:script.value,language:$("language").value,voice_id:selectedVoice,consent:true})});
    currentJob=j.id;$("activePanel").hidden=false;$("resultAudio").innerHTML="";
    await pollJob();if(pollTimer)clearInterval(pollTimer);pollTimer=setInterval(pollJob,1800);
    $("activePanel").scrollIntoView({behavior:"smooth",block:"center"});
  }catch(e){alert(e.message)}
  finally{$("generateBtn").disabled=false}
};
$("pauseBtn").onclick=async()=>{if(currentJob)await api(`/api/jobs/${currentJob}/pause`,{method:"POST"});await pollJob()};
$("resumeBtn").onclick=async()=>{if(currentJob){await api(`/api/jobs/${currentJob}/resume`,{method:"POST"});if(!pollTimer)pollTimer=setInterval(pollJob,1800)}};
$("cancelBtn").onclick=async()=>{if(currentJob){await api(`/api/jobs/${currentJob}/cancel`,{method:"POST"});await pollJob()}};
async function refreshHistory(){
  const jobs=await api("/api/jobs"),root=$("history");root.innerHTML="";
  if(!jobs.length){root.innerHTML='<p class="empty">Your completed and recent jobs will appear here.</p>';return}
  jobs.forEach(j=>{
    const row=document.createElement("div");row.className="history-row";
    const left=document.createElement("div");left.innerHTML=`<b>${j.id}</b><small>${j.status} · ${j.completed}/${j.total} chunks</small>`;
    const actions=document.createElement("div");actions.className="row-actions";
    if(j.status==="completed"){const a=document.createElement("a");a.href=`/api/jobs/${j.id}/audio`;a.download=`voxora-${j.id}.mp3`;a.textContent="Download";a.className="download-link";actions.appendChild(a)}
    if(["paused","error","queued"].includes(j.status)){const b=document.createElement("button");b.textContent="Resume";b.onclick=async()=>{currentJob=j.id;$("activePanel").hidden=false;await api(`/api/jobs/${j.id}/resume`,{method:"POST"});if(pollTimer)clearInterval(pollTimer);pollTimer=setInterval(pollJob,1800)};actions.appendChild(b)}
    const del=document.createElement("button");del.textContent="Delete";del.onclick=async()=>{await api(`/api/jobs/${j.id}`,{method:"DELETE"});await refreshHistory()};actions.appendChild(del);
    row.append(left,actions);root.appendChild(row);
  });
}
(async()=>{updateCounts();try{await refreshVoices();await refreshHistory()}catch(e){console.error(e)}})();
