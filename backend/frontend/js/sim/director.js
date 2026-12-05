/** Pace the visual cue queue while the reducer receives events immediately. */
export class Director{
  constructor({breachMs=1200,repairMs=1200,otherMs=240}={}){this.queue=[];this.running=false;this.speed=1;this.breachMs=breachMs;this.repairMs=repairMs;this.otherMs=otherMs;this.timer=null;this.wake=null;}
  enqueue(event,paint){this.queue.push({event,paint});if(!this.running)this.drain();}
  async drain(){
    this.running=true;
    while(this.queue.length){
      const cue=this.queue.shift();cue.paint(cue.event);
      const duration=cue.event.type==='patch.accepted'?this.repairMs:
        cue.event.type==='scenario.finished'&&!cue.event.data?.passed?this.breachMs:this.otherMs;
      await new Promise(resolve=>{this.wake=resolve;this.timer=setTimeout(resolve,Math.max(50,duration/this.speed));});
      this.wake=null;this.timer=null;
    }
    this.running=false;this.timer=null;
  }
  /** Flush every pending cue immediately for the skip hotkey. */
  skip(){
    if(this.timer)clearTimeout(this.timer);
    this.queue.splice(0).forEach(cue=>cue.paint(cue.event));
    this.timer=null;this.wake?.();this.wake=null;
  }
}
