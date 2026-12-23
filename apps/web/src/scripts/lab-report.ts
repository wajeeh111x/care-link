type Point = {x:number;y:number};
export type Mark = {kind:string;color:string;points:Point[]};
export type Study = {
  title:string; model:string; results:string[]; notes:string; count:number;
  date:string; dimensions:string; boxes:boolean;
};

export function drawMark(ctx:CanvasRenderingContext2D, mark:Mark) {
  const a=mark.points[0]!, b=mark.points[mark.points.length-1]!;
  const unit=Math.max(1,Math.min(ctx.canvas.width,ctx.canvas.height)/340);
  ctx.save();
  ctx.strokeStyle=mark.color;
  ctx.lineWidth=unit*1.5;
  ctx.lineCap="round";
  ctx.lineJoin="round";
  ctx.beginPath();
  ctx.moveTo(a.x,a.y);
  if(mark.kind==="box")ctx.rect(a.x,a.y,b.x-a.x,b.y-a.y);
  else if(mark.kind==="ellipse"){
    ctx.beginPath();
    ctx.ellipse((a.x+b.x)/2,(a.y+b.y)/2,Math.abs(a.x-b.x)/2,Math.abs(a.y-b.y)/2,0,0,Math.PI*2);
  }else if(mark.kind==="arrow"){
    ctx.lineTo(b.x,b.y);
    const angle=Math.atan2(b.y-a.y,b.x-a.x);
    const length=Math.min(10*unit,Math.hypot(b.x-a.x,b.y-a.y)*.5);
    for(const d of [-.5,.5]){
      ctx.moveTo(b.x,b.y);
      ctx.lineTo(b.x-length*Math.cos(angle+d),b.y-length*Math.sin(angle+d));
    }
  }else{
    if(mark.kind==="highlight"){ctx.globalAlpha=.38;ctx.lineWidth=unit*9;}
    for(const p of mark.points)ctx.lineTo(p.x,p.y);
  }
  ctx.stroke();
  ctx.restore();
}

// Fixed A4 pages. Only encoded JPEG bytes enter the PDF streams.
function pdf(pages:Uint8Array[]){
  const parts:BlobPart[]=[],offsets:number[]=[];
  let size=0;
  function write(s:string|Uint8Array){
    const bytes=typeof s==="string"?new TextEncoder().encode(s):new Uint8Array(s);
    parts.push(bytes.buffer);
    size+=bytes.length;
  }
  function object(id:number,body:string,stream?:Uint8Array){
    offsets[id]=size;
    write(id+" 0 obj\n<< "+body);
    if(stream){
      write(" /Length "+stream.length+" >>\nstream\n");
      write(stream);
      write("\nendstream");
    }else write(" >>");
    write("\nendobj\n");
  }
  write("%PDF-1.4\n");
  object(1,"/Type /Catalog /Pages 2 0 R");
  object(2,"/Type /Pages /Count "+pages.length+" /Kids ["+pages.map((_,i)=>(3+i*3)+" 0 R").join(" ")+"]");
  pages.forEach((bytes,i)=>{
    const n=3+i*3;
    object(n,"/Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /XObject << /Im "+(n+1)+" 0 R >> >> /Contents "+(n+2)+" 0 R");
    object(n+1,"/Type /XObject /Subtype /Image /Width 1190 /Height 1684 /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode",bytes);
    object(n+2,"",new TextEncoder().encode("q 595 0 0 842 0 0 cm /Im Do Q"));
  });
  const start=size;
  write("xref\n0 "+offsets.length+"\n0000000000 65535 f \n");
  for(const pos of offsets.slice(1))write(String(pos).padStart(10,"0")+" 00000 n \n");
  write("trailer\n<< /Size "+offsets.length+" /Root 1 0 R >>\nstartxref\n"+start+"\n%%EOF\n");
  return new Blob(parts,{type:"application/pdf"});
}

export function makeReport(image:HTMLCanvasElement,study:Study){
  const page=document.createElement("canvas");
  page.width=1190;page.height=1684;
  const ctx=page.getContext("2d")!;
  const pages:Uint8Array[]=[];
  const ink="#10283c",teal="#007469",muted="#425b6f";
  let y=0;
  function rect(x:number,top:number,w:number,h:number,color:string){
    ctx.fillStyle=color;ctx.fillRect(x,top,w,h);
  }
  function text(s:string,x:number,top:number,size=24,color=ink,weight=400){
    ctx.font=weight+" "+size+"px sans-serif";ctx.fillStyle=color;ctx.fillText(s,x,top);
  }
  function begin(){
    rect(0,0,1190,1684,"white");rect(0,0,1190,118,ink);
    rect(75,55,38,10,"#5de4ce");rect(89,41,10,38,"#5de4ce");
    text("CARELINK   /   IMAGE LAB",132,70,27,"white",700);
    text("SYNTHETIC RESEARCH ONLY",747,69,22,"#75e6d8",700);
    text(study.title,74,201,48,ink,700);
    text(study.date+"   •   "+study.dimensions,76,249,23,muted);
    y=310;
  }
  function finish(){
    rect(74,1548,1042,2,"#cbd9de");
    text("Experimental output only. Do not use for diagnosis or treatment.",74,1602,22,ink,700);
    text("Page "+(pages.length+1),1008,1602,21,muted);
    text("Scores are model outputs. Missing labels remain unknown.",74,1639,20,muted);
    const jpeg=page.toDataURL("image/jpeg",.94).split(",")[1];
    if(!jpeg)throw new Error("Encoding failed");
    pages.push(Uint8Array.from(atob(jpeg),c=>c.charCodeAt(0)));
  }
  function space(h:number){if(y+h>1530){finish();begin();}}
  function heading(title:string){
    space(110);text(title,74,y,23,teal,700);y+=42;
  }
  function paragraph(value:string){
    ctx.font="400 24px sans-serif";
    for(const row of value.split(/\r?\n/)){
      let line="";
      for(const word of row.split(/\s+/)){
        if(ctx.measureText(line+" "+word).width>1020&&line){
          space(36);text(line,74,y);y+=36;line="";
        }
        if(line)line+=" ";
        for(const char of word){
          if(ctx.measureText(line+char).width>1020){space(36);text(line,74,y);y+=36;line="";}
          line+=char;
        }
      }
      space(36);text(line,74,y);y+=36;
    }
    y+=12;
  }
  begin();
  rect(74,288,1042,650,"#071321");
  const f=Math.min(1042/image.width,650/image.height);
  ctx.drawImage(image,595-image.width*f/2,613-image.height*f/2,image.width*f,image.height*f);
  text("Manual annotations: "+study.count+"     •     "+(study.boxes?"Numbered gold boxes from the model":"No model boxes shown"),74,978,22,muted);
  y=1050;heading("MODEL OUTPUT");paragraph(study.model);
  if(!study.results.length)paragraph("No model scores available for this image.");
  for(const line of study.results)paragraph(line);
  y+=18;heading("REVIEWER NOTES");paragraph(study.notes.trim()||"No notes added.");
  finish();
  return pdf(pages);
}
