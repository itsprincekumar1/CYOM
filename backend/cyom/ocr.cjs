const {createWorker}=require("tesseract.js")
const fs=require("node:fs")
const path=require("node:path")
const os=require("node:os")
async function main(){
 const language=process.env.CYOM_OCR_LANGUAGE||"eng"
 if(!["eng","hin","urd","san","pan"].includes(language)) throw Error("Unsupported language")
 const codes=[...new Set([language,"eng"])]
 const image=fs.readFileSync(0)
 const dir=fs.mkdtempSync(path.join(os.tmpdir(),"cyom-lang-"))
 try{
  for(const code of codes){
   const {langPath}=require("@tesseract.js-data/"+code)
   const file=code+".traineddata.gz"
   fs.copyFileSync(path.join(langPath,file),path.join(dir,file))
  }
  const worker=await createWorker(codes.join("+"),1,{langPath:dir,cacheMethod:"none"})
  try{
    const {data}=await worker.recognize(image)
    process.stdout.write(JSON.stringify({text:data.text,confidence:data.confidence}))
  }finally{await worker.terminate()}
 }finally{
   for(const code of codes)fs.rmSync(path.join(dir,code+".traineddata.gz"),{force:true})
   fs.rmdirSync(dir)
 }
}
main().catch(()=>process.exit(1))
